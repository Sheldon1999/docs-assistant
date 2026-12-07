# CORS { #cors }

Cross-Origin Resource Sharing (CORS) lets a frontend running on a different
origin call your API from the browser.

## Enabling CORS { #enabling-cors }

Add `CORSMiddleware` to your application and configure `allow_origins` with
the list of origins that are allowed to make requests.

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://example.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

Without this middleware, browsers block cross-origin requests by default.
