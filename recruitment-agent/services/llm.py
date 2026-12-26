
import os

from dotenv import load_dotenv


load_dotenv()


def get_openrouter_config() -> dict[str, str]:
    """
    Load and validate OpenRouter configuration.
    """

    load_dotenv(override=False)

    api_key = os.getenv("OPENROUTER_API_KEY")
    model_name = os.getenv("OPENROUTER_MODEL")

    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY is missing from .env"
        )

    if not model_name:
        raise ValueError(
            "OPENROUTER_MODEL is missing from .env"
        )

    return {
        "api_key": api_key,
        "model": model_name
    }


def get_chat_model():
    """
    Create a LangChain ChatOpenRouter model.

    No reasoning=none parameter is supplied.
    """

    config = get_openrouter_config()

    from langchain_openrouter import ChatOpenRouter

    return ChatOpenRouter(
        model=config["model"],
        api_key=config["api_key"],
        temperature=0,
        max_tokens=8192,
        max_retries=1,
        timeout=90
    )
