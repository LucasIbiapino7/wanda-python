from fastapi import APIRouter, Depends
from wanda_python.services.validate_service import ValidateService
from wanda_python.schema.validate_dto import ValidateRequest, ValidateResponse

router = APIRouter()

# Função que faz a injeção da dependência do validateService
def get_validate_service() -> ValidateService:
    return ValidateService()

@router.post("/feedback", response_model=ValidateResponse)
async def validate(data: ValidateRequest, service: ValidateService = Depends(get_validate_service)):
    # Chama o método do serviço
    return await service.feedback(data)

@router.post("/validate", response_model=ValidateResponse)
async def validate(data: ValidateRequest, service: ValidateService = Depends(get_validate_service)):
    # Chama o método do serviço
    return await service.validate(data)

@router.post("/run", response_model=ValidateResponse)
async def validate(data: ValidateRequest, service: ValidateService = Depends(get_validate_service)):
    # Chama o método do serviço
    return await service.run(data)
