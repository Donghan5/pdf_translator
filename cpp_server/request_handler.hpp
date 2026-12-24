#pragma once

#include <string>

#include <nlohmann/json.hpp>

#include "vector_db.hpp"

// Answers the JSON requests "store" and "search" (claude.md, section 6).
class RequestHandler {
public:
    // Never throws for a bad request: the answer then has the status "error".
    std::string handle(const std::string& message);

private:
    VectorDB db_;

    nlohmann::json dispatch(const nlohmann::json& request);
    nlohmann::json store(const nlohmann::json& request);
    nlohmann::json search(const nlohmann::json& request) const;
};
