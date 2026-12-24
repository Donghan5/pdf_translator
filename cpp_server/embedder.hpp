#pragma once

#include <cstddef>
#include <string>
#include <vector>

constexpr std::size_t EMBED_DIM = 4096;

// Turns a text into a vector of length 1: every word is hashed to one of
// EMBED_DIM positions, which counts how often it occurs. Texts that share many
// words get similar vectors. Synonyms and translations are not recognised.
std::vector<float> embed(const std::string& text);
