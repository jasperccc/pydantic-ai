import uuid

from fastapi import APIRouter, Depends, Response

from app.dependencies.auth import current_user
from app.dependencies.services import get_project_service
from app.models import User
from app.schemas.conversation import ConversationOut
from app.schemas.file import FileOut
from app.schemas.project import ProjectCreate, ProjectOut, ProjectSummary, ProjectUpdate
from app.services.project_service import ProjectService

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=list[ProjectSummary])
async def list_projects(
    archived: bool = False,
    user: User = Depends(current_user),
    service: ProjectService = Depends(get_project_service),
):
    return await service.list(user.id, archived=archived)


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(
    body: ProjectCreate,
    user: User = Depends(current_user),
    service: ProjectService = Depends(get_project_service),
):
    return await service.create(user.id, body.name, body.description)


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: uuid.UUID,
    body: ProjectUpdate,
    user: User = Depends(current_user),
    service: ProjectService = Depends(get_project_service),
):
    return await service.update(
        project_id,
        user.id,
        name=body.name,
        description=body.description,
        archived=body.archived,
    )


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: uuid.UUID,
    confirm: bool = False,
    user: User = Depends(current_user),
    service: ProjectService = Depends(get_project_service),
):
    await service.delete(project_id, user.id, confirm=confirm)
    return Response(status_code=204)


@router.get(
    "/projects/{project_id}/conversations", response_model=list[ConversationOut]
)
async def list_project_conversations(
    project_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ProjectService = Depends(get_project_service),
):
    return await service.conversations(project_id, user.id)


@router.get("/projects/{project_id}/files", response_model=list[FileOut])
async def list_project_files(
    project_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ProjectService = Depends(get_project_service),
):
    return await service.files(project_id, user.id)
