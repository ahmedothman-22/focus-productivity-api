import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.logging_config import setup_logging
from app.model_service import (
    FEATURE_COLUMNS,
    ModelNotLoadedError,
    ProductivityModelService,
    get_model_service,
)
from app.schemas import HealthResponse, PredictionRequest, PredictionResponse
from app.security import require_api_key, validate_api_key_config

# Configure structured logging
setup_logging()
logger = logging.getLogger("productivity_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Validate API key configuration at startup (fail fast on Vercel if not set)
    validate_api_key_config(require_in_production=True)
    # Load model at startup using the global singleton
    get_model_service().load()
    yield


app = FastAPI(
    title="Student Productivity Prediction API",
    description=(
        "Standalone REST API serving the pre-trained Linear Regression pipeline "
        "for predicting student productivity_score (0-100)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Returns clean, Flutter-friendly JSON details when fields are missing or out of range."""
    errors = []
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err.get("loc", []) if loc != "body")
        errors.append(
            {
                "field": field or "body",
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
        )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Invalid or missing input features.",
            "errors": errors,
        },
    )


@app.get("/", tags=["Root"])
def root():
    return {
        "service": "Student Productivity Prediction API",
        "version": "1.0.0",
        "endpoints": {
            "health": "GET /health",
            "predict": "POST /predict",
            "docs": "GET /docs",
        },
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check(model_service: ProductivityModelService = Depends(get_model_service)) -> HealthResponse | JSONResponse:
    if not model_service.is_loaded:
        model_service.load()

    if not model_service.is_loaded:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=HealthResponse(
                status="degraded",
                model_loaded=False,
                expected_features=FEATURE_COLUMNS,
                message=model_service.load_error,
            ).model_dump(),
        )

    return HealthResponse(
        status="ok",
        model_loaded=True,
        expected_features=FEATURE_COLUMNS,
        message="Pre-trained Linear Regression pipeline is loaded and ready.",
    )


@app.post(
    "/predict",
    response_model=PredictionResponse,
    tags=["Prediction"],
    dependencies=[Depends(require_api_key)],
)
def predict_productivity(
    payload: PredictionRequest,
    model_service: ProductivityModelService = Depends(get_model_service),
) -> PredictionResponse:
    try:
        return model_service.predict(payload)
    except ModelNotLoadedError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Prediction failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Prediction failed due to an internal error.",
        ) from exc
