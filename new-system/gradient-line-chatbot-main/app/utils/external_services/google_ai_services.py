import os
import json
import traceback
from dotenv import load_dotenv
from typing import Literal, Optional
from google import genai
from pydantic import BaseModel

load_dotenv()


class GoogleGenAIService:
    def __init__(self, api_key: Optional[str] = os.getenv("GEMINI_API_KEY")):
        self.client = genai.Client(api_key=api_key)

    def get_json_output(self, response_text: str):
        try:
            response_json = json.loads(
                response_text.replace("```json", "").replace("```", "").strip()
            )
            return response_json
        except Exception as e:
            print("Error parsing JSON response:", traceback.format_exc())
            return None

    def generate_content(
        self,
        contents: list,
        model: str = "gemini-2.0-flash",
        response_format: Literal["text", "json"] = "text",
        response_schema: Optional[BaseModel] = None,
        format_output: bool = True,
    ):
        if response_format not in ['text', 'json']:
            raise ValueError(f"Invalid response format: {response_format}")

        if isinstance(contents, str):
            contents = [contents]

        response_mime_type = (
            "application/json" if response_format == "json" else "text/plain"
        )

        config = {
            "response_mime_type": response_mime_type,
            "response_schema": response_schema if response_schema else None,
        }

        response = self.client.models.generate_content(
            contents=contents,
            model=model,
            config=config,
        )

        if format_output:
            if response_format == "json":
                if response_schema is not None:
                    response = response_schema(**response.parsed)
                else:
                    response = self.get_json_output(response.text)
            else:
                response = response.text

        return response
