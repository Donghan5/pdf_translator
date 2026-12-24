"""Tests for groq_client.py — lazy creation of the shared client."""

from unittest.mock import patch

import pytest

import groq_client


class TestGetClient:
    def test_missing_key_raises(self):
        with patch("config.GROQ_API_KEY", ""):
            with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
                groq_client.get_client()

    def test_creates_client_once(self):
        with patch("config.GROQ_API_KEY", "test-key"), \
             patch("groq_client.Groq") as mock_groq:
            assert groq_client.get_client() is mock_groq.return_value
            assert groq_client.get_client() is mock_groq.return_value
            mock_groq.assert_called_once_with(api_key="test-key")
