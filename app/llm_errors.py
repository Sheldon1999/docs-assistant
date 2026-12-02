import logging
from contextlib import contextmanager

import openai
from fastapi import HTTPException, status
from instructor.core.exceptions import InstructorRetryException

logger = logging.getLogger(__name__)

def _to_http(e: openai.OpenAIError) -> HTTPException:
    if isinstance(e, openai.APIConnectionError):
        logger.warning("LLM provider unreachable: %s", e)
        retry_after = e.response.headers.get("retry-after")
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="LLM rate limit reached, retry later", headers={"Retry-After": retry_after} if retry_after else None)
    logger.warning("LLM provider error: %s", e)
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="LLM provider error")

@contextmanager
def upstream_errors():
    try:
        yield
    except InstructorRetryException as e:
        if isinstance(e.__cause__, openai.OpenAIError):
            raise _to_http(e.__cause__) from e
        logger.warning("LLM output invalid after retries: %s", e)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="The model could not produce a valid result") from e
    except openai.OpenAIError as e:
        raise _to_http(e.__cause__) from e

    