#include "vector_db.hpp"

#include <algorithm>
#include <numeric>
#include <utility>

void VectorDB::store(VectorEntry entry) {
    std::string chunk_id = entry.chunk_id;
    entries_.insert_or_assign(std::move(chunk_id), std::move(entry));
}

std::vector<SearchResult> VectorDB::search(const std::vector<float>& query_embedding,
                                           int top_k,
                                           const std::string& doc_id) const {
    std::vector<SearchResult> results;
    for (const auto& [chunk_id, entry] : entries_) {
        if (!doc_id.empty() && entry.doc_id != doc_id) {
            continue;
        }
        // For vectors of length 1 the dot product is the cosine similarity.
        const float score = std::inner_product(
            query_embedding.begin(), query_embedding.end(), entry.embedding.begin(), 0.0f);
        results.push_back({&entry, score});
    }

    const auto count = std::min(results.size(), static_cast<std::size_t>(std::max(top_k, 0)));
    std::partial_sort(results.begin(), results.begin() + count, results.end(),
                      [](const SearchResult& a, const SearchResult& b) {
                          return a.score > b.score;
                      });
    results.resize(count);
    return results;
}
