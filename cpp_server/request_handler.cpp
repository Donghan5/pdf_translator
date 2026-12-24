#include "request_handler.hpp"

#include <stdexcept>

#include "embedder.hpp"

using nlohmann::json;

namespace {

std::string required_string(const json& request, const char* field) {
    const auto value = request.find(field);
    if (value == request.end() || !value->is_string()) {
        throw std::invalid_argument(std::string("Missing or invalid '") + field + "' field");
    }
    return value->get<std::string>();
}

}  // namespace

std::string RequestHandler::handle(const std::string& message) {
    json response;
    try {
        response = dispatch(json::parse(message));
    } catch (const std::exception& e) {
        response = {{"status", "error"}, {"message", e.what()}};
    }
    // Replaces invalid UTF-8 instead of throwing.
    return response.dump(-1, ' ', false, json::error_handler_t::replace);
}

json RequestHandler::dispatch(const json& request) {
    const std::string action = required_string(request, "action");
    if (action == "store") {
        return store(request);
    }
    if (action == "search") {
        return search(request);
    }
    throw std::invalid_argument("Unknown action: " + action);
}

json RequestHandler::store(const json& request) {
    const std::string text = required_string(request, "text");
    db_.store({
        required_string(request, "chunk_id"),
        required_string(request, "doc_id"),
        text,
        request.value("metadata", json::object()),
        embed(text),
    });
    return {{"status", "ok"}};
}

json RequestHandler::search(const json& request) const {
    const auto found = db_.search(embed(required_string(request, "query")),
                                  request.value("top_k", 5),
                                  request.value("doc_id", std::string()));

    json results = json::array();
    for (const auto& [entry, score] : found) {
        results.push_back({
            {"chunk_id", entry->chunk_id},
            {"score", score},
            {"text", entry->text},
            {"metadata", entry->metadata},
        });
    }
    return {{"status", "ok"}, {"results", results}};
}
