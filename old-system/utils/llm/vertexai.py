import os
import time
from typing import Literal
import traceback
from dotenv import load_dotenv

import google.generativeai as genai

load_dotenv()

from typing import Optional
from google.oauth2 import service_account
from google.cloud import aiplatform
from vertexai.language_models import ChatModel, InputOutputTextPair, TextGenerationModel
import json
import re


load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")



class VertexAI:
    def __init__(
        self,
        # api_key: str = os.getenv("GOOGLE_API_KEY"),
        api_key: str = GEMINI_API_KEY,
        model_name: str = "models/gemini-2.5-flash",
    ):
        self.genai = genai
        self.genai.configure(api_key=api_key)
        self.model_name = model_name

    def run_prompt(
        self,
        prompt: list,
        model_name: str = None,
        request_options: dict = None,
        temperature: float = 0.0,
        top_p: float = 0.95,
        top_k: int = 40,
        max_output_tokens: int = 2048,
        response_format: Literal["text", "json"] = "text",
    ):
        if response_format not in ["text", "json"]:
            raise ValueError(f"Invalid response format: {response_format}")
        if model_name is None:
            model_name = self.model_name

        if response_format == "json":
            model = self.genai.GenerativeModel(
                model_name=model_name,
                generation_config={"response_mime_type": "application/json"},
            )
        else:
            model = self.genai.GenerativeModel(
                model_name=model_name,
                generation_config={"response_mime_type": "text/plain"},
            )

        if request_options is None:
            request_options = {}

        response = model.generate_content(prompt, request_options=request_options)

        return response
