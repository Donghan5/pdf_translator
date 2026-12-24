#include "server.hpp"

#include <cerrno>
#include <csignal>
#include <cstring>
#include <iostream>
#include <memory>
#include <stdexcept>

#include <netdb.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include "connection.hpp"

namespace {

constexpr int BACKLOG = 8;
constexpr int POLL_INTERVAL_MS = 1000;

volatile std::sig_atomic_t stop_requested = 0;

void request_stop(int) {
    stop_requested = 1;
}

void install_signal_handlers() {
    struct sigaction action{};
    action.sa_handler = request_stop;
    sigaction(SIGINT, &action, nullptr);
    sigaction(SIGTERM, &action, nullptr);
    // Writing to a client that has left must fail, not end the process.
    signal(SIGPIPE, SIG_IGN);
}

std::runtime_error system_error(const std::string& what) {
    return std::runtime_error(what + ": " + std::strerror(errno));
}

int open_listener(const std::string& host, int port) {
    addrinfo hints{};
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    addrinfo* found = nullptr;
    const int code = getaddrinfo(host.c_str(), std::to_string(port).c_str(), &hints, &found);
    if (code != 0) {
        throw std::runtime_error("Unknown host " + host + ": " + gai_strerror(code));
    }
    const std::unique_ptr<addrinfo, decltype(&freeaddrinfo)> address(found, freeaddrinfo);

    const int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) {
        throw system_error("Failed to create socket");
    }
    const int reuse = 1;
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse));
    if (bind(fd, address->ai_addr, address->ai_addrlen) < 0 || listen(fd, BACKLOG) < 0) {
        const auto error = system_error("Failed to listen on port " + std::to_string(port));
        close(fd);
        throw error;
    }
    return fd;
}

}  // namespace

Server::Server(const std::string& host, int port) : listen_fd_(open_listener(host, port)) {
    std::cout << "[vectordb] Listening on " << host << ":" << port << std::endl;
}

Server::~Server() {
    close(listen_fd_);
}

void Server::run() {
    install_signal_handlers();
    while (!stop_requested) {
        // Wakes up regularly, in case the signal arrives just before poll().
        pollfd listener{listen_fd_, POLLIN, 0};
        if (poll(&listener, 1, POLL_INTERVAL_MS) <= 0) {
            continue;
        }
        const int client_fd = accept(listen_fd_, nullptr, nullptr);
        if (client_fd >= 0) {
            serve_client(client_fd);
        }
    }
    std::cout << "\n[vectordb] Shutting down." << std::endl;
}

// A client that leaves early or breaks the protocol must not stop the server.
void Server::serve_client(int client_fd) {
    Connection connection(client_fd);
    try {
        connection.write_message(handler_.handle(connection.read_message()));
    } catch (const std::exception& e) {
        std::cerr << "[vectordb] Client dropped: " << e.what() << std::endl;
    }
}
