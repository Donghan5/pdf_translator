#include "embedder.hpp"

#include <cctype>
#include <cmath>
#include <functional>

namespace {

// Bytes from 0x80 are parts of UTF-8 characters, such as Korean or accented letters.
bool is_word_char(unsigned char c) {
    return std::isalnum(c) || c >= 0x80;
}

std::vector<std::string> split_into_words(const std::string& text) {
    std::vector<std::string> words;
    std::string word;
    for (unsigned char c : text) {
        if (is_word_char(c)) {
            word += static_cast<char>(std::tolower(c));
        } else if (!word.empty()) {
            words.push_back(word);
            word.clear();
        }
    }
    if (!word.empty()) {
        words.push_back(word);
    }
    return words;
}

void normalize(std::vector<float>& vec) {
    float sum = 0.0f;
    for (float v : vec) {
        sum += v * v;
    }
    if (sum == 0.0f) {
        return;
    }
    const float length = std::sqrt(sum);
    for (float& v : vec) {
        v /= length;
    }
}

}  // namespace

std::vector<float> embed(const std::string& text) {
    std::vector<float> vec(EMBED_DIM, 0.0f);
    for (const std::string& word : split_into_words(text)) {
        vec[std::hash<std::string>{}(word) % EMBED_DIM] += 1.0f;
    }
    normalize(vec);
    return vec;
}
