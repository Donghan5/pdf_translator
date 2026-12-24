#pragma once

#include <string>

#include "request_handler.hpp"

// Accepts TCP connections and answers one request on each of them.
class Server {
public:
    Server(const std::string& host, int port);
    ~Server();

    Server(const Server&) = delete;
    Server& operator=(const Server&) = delete;

    // Blocks until the process receives SIGINT or SIGTERM.
    void run();

private:
    int listen_fd_;
    RequestHandler handler_;

    void serve_client(int client_fd);
};
