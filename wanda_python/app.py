from dotenv import load_dotenv
load_dotenv()

import logging
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from wanda_python.controllers import validate_controller, session_controller
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from wanda_python.http_errors import (
    LogUnexpectedErrorMiddleware, PropagateResponseErrorMiddleware, is_new_server_error, log_validation_error,
)
from wanda_python.logging_config import setup_logging
from wanda_python.otel import configure_otel

# A OpenAI pode definir seu nível de log durante a importação dos controllers.
setup_logging(configure_otel())
logging.getLogger('uvicorn.error').addFilter(is_new_server_error)

app = FastAPI()
app.add_exception_handler(RequestValidationError, log_validation_error)
# Registra dentro do span HTTP e propaga falhas de respostas iniciadas fora dele.
app.add_middleware(LogUnexpectedErrorMiddleware)
FastAPIInstrumentor.instrument_app(app)
app.add_middleware(PropagateResponseErrorMiddleware)

# Registrar as rotas
app.include_router(validate_controller.router, prefix="/api", tags=["Validation"])
app.include_router(session_controller.router, prefix="/api", tags=["Session"])

