#pragma once

#include <string>
#include <unordered_map>
#include <vector>

#include <nlohmann/json.hpp>

struct VectorEntry {
    std::string chunk_id;
    std::string doc_id;
    std::string text;
    nlohmann::json metadata;
    std::vector<float> embedding;  // length 1, see embed()
};

struct SearchResult {
    const VectorEntry* entry;  // valid until the next store()
    float score;
};

// Keeps all entries in memory. They are lost when the server stops.
class VectorDB {
public:
    // Adds an entry, or replaces the one with the same chunk_id.
    void store(VectorEntry entry);

    // Returns the top_k most similar entries, best first, of all documents or
    // only of doc_id if it is not empty. Compares with every entry.
    std::vector<SearchResult> search(const std::vector<float>& query_embedding,
                                     int top_k,
                                     const std::string& doc_id = "") const;

private:
    std::unordered_map<std::string, VectorEntry> entries_;  // by chunk_id
};
