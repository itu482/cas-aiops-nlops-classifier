from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel
from prometheus_client import make_asgi_app

from app import classifier
from app.batcher import Batcher

classify_batcher = Batcher(classifier.classify)


@asynccontextmanager
async def lifespan(app: FastAPI):
    classifier.load_pipeline()
    await classify_batcher.start()
    yield
    await classify_batcher.stop()


app = FastAPI(lifespan=lifespan)
app.mount("/metrics", make_asgi_app())


@app.get("/health")
def health():
    return {"status": "ok"}


class ClassifyRequest(BaseModel):
    comment: str


class ClassifyResponse(BaseModel):
    comment: str
    label: str
    score: float


@app.post("/classify", response_model=ClassifyResponse)
async def classify_comment(req: ClassifyRequest):
    result = await classify_batcher.enqueue(req.comment)
    return ClassifyResponse(comment=req.comment, **result)
