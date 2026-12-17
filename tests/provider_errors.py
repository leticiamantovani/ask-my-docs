from google.genai.errors import APIError
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError


def provider_error(code: int) -> ChatGoogleGenerativeAIError:
    """Build the error the way langchain-google-genai raises it: SDK error as the cause."""
    sdk_error = APIError(code, {"error": {"code": code, "message": "boom", "status": "X"}})
    try:
        raise ChatGoogleGenerativeAIError(f"Error calling model ({code})") from sdk_error
    except ChatGoogleGenerativeAIError as e:
        return e
