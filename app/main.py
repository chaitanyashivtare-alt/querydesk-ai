from fastapi import FastAPI

app = FastAPI(
    title="QueryDesk AI – EduSarthi",
    description="A textbook-grounded multilingual AI learning assistant powered by QueryDesk AI.",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
