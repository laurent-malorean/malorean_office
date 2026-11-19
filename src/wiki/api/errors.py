"""Erreurs métier → réponses HTTP, partagées par toutes les API."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from wiki.application.ports import (
    AlreadyExists,
    InvalidWorkspace,
    PageNotFound,
    PropertyNotFound,
    VersionNotFound,
    AttachmentNotFound,
    AttachmentTooLarge,
    FetchError,
    TrashEntryNotFound,
    VersionConflict,
    WorkspaceNotFound,
)
from wiki.application.imports import NotAPdf, NotAWebPage
from wiki.domain.crm import (
    InvalidAction,
    InvalidSteps,
    InvalidCompanyChange,
    InvalidProject,
    NotACompany,
    NotACrm,
    NotAnAction,
    NotAPerson,
    NotAProject,
)
from wiki.domain.card_body import ForeignComment, InvalidCard
from wiki.domain.kanban import InvalidBoard, NotABoard, NotACard
from wiki.domain.planning import InvalidMonth
from wiki.domain.mindmap import InvalidMindMap, NodeNotFound, NotAMindMap
from wiki.domain.editing import AmbiguousSection, InvalidBlockPosition, SectionNotFound
from wiki.domain.model import PageHasNoSubPages, CannotDeleteMainPage, CannotMovePage, InvalidAttachment, InvalidPageId, InvalidProperty, InvalidTitle, PageId

# (erreur, code HTTP, message) ; {error} est remplacé par le détail de l'erreur.
_ERRORS: list[tuple[type[Exception], int, str]] = [
    (WorkspaceNotFound, 404, "introuvable : {error}"),
    (PageNotFound, 404, "introuvable : {error}"),
    (TrashEntryNotFound, 404, "introuvable dans la corbeille : {error}"),
    (PropertyNotFound, 404, "propriété introuvable : {error}"),
    (VersionNotFound, 404, "version introuvable : {error}"),
    (AttachmentNotFound, 404, "fichier introuvable : {error}"),
    (AttachmentTooLarge, 413, "« {error} » est trop gros pour être joint."),
    (InvalidAttachment, 422, "pièce jointe refusée : {error}"),
    (NotAPdf, 422, "{error}"),
    (NotAWebPage, 422, "{error}"),
    (FetchError, 422, "Document non récupéré : {error}"),
    (VersionConflict, 409, "La page a été modifiée entre-temps : rechargez-la avant d'enregistrer."),
    (AlreadyExists, 409, "« {error} » existe déjà à cet endroit."),
    (InvalidTitle, 422, "titre invalide : {error}"),
    (InvalidMonth, 422, "mois refusé : {error}"),
    (InvalidProperty, 422, "propriété refusée : {error}"),
    (CannotDeleteMainPage, 422, "La page principale ne peut pas être supprimée."),
    (CannotMovePage, 422, "Déplacement impossible : {error}."),
    (InvalidBlockPosition, 422, "{error}"),
    (InvalidMindMap, 422, "carte refusée : {error}"),
    (NodeNotFound, 404, "nœud introuvable : {error}"),
    (NotAMindMap, 422, "{error}"),
    (PageHasNoSubPages, 422, "{error}."),
    (ForeignComment, 422, "commentaire refusé : {error}"),
    (InvalidBoard, 422, "tableau refusé : {error}"),
    (InvalidCard, 422, "carte refusée : {error}"),
    (NotABoard, 422, "{error}"),
    (NotACard, 422, "{error}"),
    (InvalidAction, 422, "action refusée : {error}"),
    (InvalidSteps, 422, "étapes refusées : {error}"),
    (NotACrm, 422, "{error}"),
    (NotAPerson, 422, "{error}"),
    (NotAnAction, 422, "{error}"),
    (NotACompany, 422, "{error}"),
    (InvalidCompanyChange, 422, "changement d'entreprise refusé : {error}"),
    (InvalidProject, 422, "projet refusé : {error}"),
    (NotAProject, 422, "{error}"),
    (SectionNotFound, 422, "Section introuvable : {error}."),
    (AmbiguousSection, 422, "Section ambiguë : {error}."),
    (InvalidWorkspace, 422, "workspace invalide : {error}"),
]


def error_message(error: Exception) -> str | None:
    """Le message destiné à l'utilisateur pour une erreur métier, ou None si elle n'en est pas une."""
    for error_type, _, message in _ERRORS:
        if isinstance(error, error_type):
            return message.format(error=error)
    return None


def install_error_handlers(app: FastAPI) -> None:
    for error_type, status, message in _ERRORS:

        def handler(_: Request, error: Exception, status: int = status, message: str = message) -> JSONResponse:
            return JSONResponse(status_code=status, content={"detail": message.format(error=error)})

        app.add_exception_handler(error_type, handler)


def parse_page_id(raw: str) -> PageId:
    try:
        return PageId.parse(raw)
    except InvalidPageId:
        raise HTTPException(status_code=404, detail=f"introuvable : {raw}") from None
