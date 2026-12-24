#include "connection.hpp"

#include <cstdint>
#include <stdexcept>

#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

namespace {

constexpr std::uint32_t MAX_MESSAGE_SIZE = 10 * 1024 * 1024;

// Clients are served one after the other, so a silent one must not block the rest.
constexpr timeval CLIENT_TIMEOUT{5, 0};

}  // namespace

Connection::Connection(int fd) : fd_(fd) {
    setsockopt(fd_, SOL_SOCKET, SO_RCVTIMEO, &CLIENT_TIMEOUT, sizeof(CLIENT_TIMEOUT));
    setsockopt(fd_, SOL_SOCKET, SO_SNDTIMEO, &CLIENT_TIMEOUT, sizeof(CLIENT_TIMEOUT));
}

Connection::~Connection() {
    close(fd_);
}

std::string Connection::read_message() {
    std::uint32_t length = 0;
    read_exact(&length, sizeof(length));
    length = ntohl(length);
    if (length == 0 || length > MAX_MESSAGE_SIZE) {
        throw std::runtime_error("Invalid message length: " + std::to_string(length));
    }

    std::string message(length, '\0');
    read_exact(message.data(), message.size());
    return message;
}

void Connection::write_message(const std::string& message) {
    const std::uint32_t length = htonl(static_cast<std::uint32_t>(message.size()));
    write_exact(&length, sizeof(length));
    write_exact(message.data(), message.size());
}

// A single read or write may transfer only a part.
void Connection::read_exact(void* buffer, std::size_t size) {
    auto* position = static_cast<char*>(buffer);
    while (size > 0) {
        const ssize_t received = read(fd_, position, size);
        if (received <= 0) {
            throw std::runtime_error("Failed to read the message");
        }
        position += received;
        size -= static_cast<std::size_t>(received);
    }
}

void Connection::write_exact(const void* buffer, std::size_t size) {
    const auto* position = static_cast<const char*>(buffer);
    while (size > 0) {
        const ssize_t sent = write(fd_, position, size);
        if (sent <= 0) {
            throw std::runtime_error("Failed to write the message");
        }
        position += sent;
        size -= static_cast<std::size_t>(sent);
    }
}
