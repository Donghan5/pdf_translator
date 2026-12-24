#pragma once

#include <cstddef>
#include <string>

// One client. In both directions a message is its length (4 bytes, big-endian)
// followed by the content. Closes the socket at the end of its life.
class Connection {
public:
    explicit Connection(int fd);
    ~Connection();

    Connection(const Connection&) = delete;
    Connection& operator=(const Connection&) = delete;

    // Both throw std::runtime_error if the client leaves or is silent for too long.
    std::string read_message();
    void write_message(const std::string& message);

private:
    int fd_;

    void read_exact(void* buffer, std::size_t size);
    void write_exact(const void* buffer, std::size_t size);
};
