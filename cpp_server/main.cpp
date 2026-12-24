#include <iostream>
#include <string>

#include "server.hpp"

int main(int argc, char* argv[]) {
    std::string host = "localhost";
    int port = 50051;

    try {
        for (int i = 1; i < argc; i += 2) {
            const std::string option = argv[i];
            if (option == "--host" && i + 1 < argc) {
                host = argv[i + 1];
            } else if (option == "--port" && i + 1 < argc) {
                port = std::stoi(argv[i + 1]);
            } else {
                std::cerr << "Usage: vectordb_server [--host HOST] [--port PORT]" << std::endl;
                return 1;
            }
        }
        Server(host, port).run();
    } catch (const std::exception& e) {
        std::cerr << "[vectordb] Fatal: " << e.what() << std::endl;
        return 1;
    }
    return 0;
}
