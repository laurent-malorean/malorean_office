"""Lecture de docs/ontology.md pour les contrôles d'ontologie : les noms « Dans le code » et les mots refusés."""

import re
from pathlib import Path

CODE_SUFFIXES = {".py", ".js", ".mjs", ".html"}
REFUSED_TITLE = "### Mots refusés dans l'interface"
NAME = re.compile(r"`([A-Za-z_][A-Za-z_0-9.]*)`")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def code_names(ontology: str) -> list[str]:
    """Les noms en code de la dernière colonne des tableaux à trois colonnes (« Dans le code »)."""
    names: list[str] = []
    for line in ontology.splitlines():
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) == 3:
            names += [name.split(".")[0] for name in NAME.findall(cells[2])]
    return sorted(set(names), key=names.index)


def _source_text(roots: list[Path]) -> str:
    files = [f for root in roots for f in root.rglob("*") if f.suffix in CODE_SUFFIXES]
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


def missing_names(ontology: str, roots: list[Path]) -> list[str]:
    source = _source_text(roots)
    return [name for name in code_names(ontology) if not re.search(rf"\b{re.escape(name)}\b", source)]


def refused_words(ontology: str) -> dict[str, str]:
    """Le tableau « Mots refusés dans l'interface » : mot refusé → mot du wiki."""
    if REFUSED_TITLE not in ontology:
        return {}
    words: dict[str, str] = {}
    for line in ontology.split(REFUSED_TITLE)[1].splitlines():
        if line.startswith("#"):
            break
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) == 2 and not set(cells[0]) <= {"-", " "} and cells[0] != "Mot refusé":
            words[cells[0]] = cells[1]
    return words


def _shown_text(file: Path) -> str:
    """Le texte d'un fichier, sans les commentaires ni les mots-clés de recherche (`keys:`), qui ne s'affichent pas."""
    lines = file.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith(("//", "*", "/*")) and "keys:" not in line)


def used_refused_words(ontology: str, web: Path) -> list[str]:
    found: list[str] = []
    for refused, chosen in refused_words(ontology).items():
        pattern = re.compile(rf"\b{re.escape(refused)}s?\b", re.IGNORECASE)
        for file in sorted(f for f in web.rglob("*") if f.suffix in CODE_SUFFIXES):
            if pattern.search(_shown_text(file)):
                found.append(f"{file.relative_to(web)} : « {refused} » — dire « {chosen} »")
    return found


# Les classes du domaine et de l'application d'avant le contrôle, absentes de l'ontologie : figées, la liste ne fait que baisser.
ONTOLOGY_TOLERATED = {
    "ActionChange", "ActionEntry", "ActionUrgency", "AddAction", "AlreadyExists", "AmbiguousSection", "ApiKeys",
    "AppendToPage", "AttachFile", "AttachmentNotFound", "AttachmentTooLarge", "Background", "BoardView",
    "BranchView", "Browser", "BulletItem", "Callout", "CannotDeleteMainPage", "CannotMovePage", "CareerStep",
    "ChangeAction", "ChangeCompany", "ChangeMindMap", "ChangeProject", "ChangePropertyNow", "ChecklistItem",
    "CodeBlock", "ColorTaken", "CompanyPerson", "CompanyView", "CreateBoard", "CreateChildPage", "CreateCompany",
    "CreateCrm", "CreateMindMap", "CreatePageAtEnd", "CreatePerson", "CreateProject", "CreateWorkspace", "Created",
    "CrmAction", "CrmView", "DayAction", "DayCrm", "DayView", "DeleteAction", "DeleteBlock", "DeleteCompany",
    "DeletePage", "DeleteProject", "Divider", "Download", "EditBlocks", "Extractor", "FetchError", "Fetcher",
    "FindPages", "FinishIntents", "ForbiddenAddress", "ForeignComment", "FoundPage", "GetBacklinks", "GetBranch",
    "GetPageSource", "GetPageTree", "GetWorkspace", "ImportPage", "ImportPageAtEnd", "ImportPdf", "ImportPdfAtEnd",
    "ImportResult", "Indexes", "InsertBlock", "InvalidAction", "InvalidAddress", "InvalidAttachment",
    "InvalidBlockPosition", "InvalidBoard", "InvalidCompanyChange", "InvalidMindMap", "InvalidPageId",
    "InvalidProject", "InvalidProperty", "InvalidTitle", "InvalidWorkspace", "LinkDefinitions", "LinkFix",
    "LinkToPage", "Links", "ListTrash", "ListWorkspaces", "Mark", "MindMapView", "MoveBlock", "MovePage",
    "NewAction", "NodeNotFound", "NotABoard", "NotACompany", "NotACrm", "NotAMindMap", "NotAPdf", "NotAPerson",
    "NotAProject", "NotAWebPage", "NotAnAction", "NumberedItem", "OpenBoard", "OpenCompany", "OpenCrm",
    "OpenMindMap", "OpenPage", "OpenPerson", "OpenVersion", "PageChange", "PageFolders", "PageHasNoSubPages",
    "PageHistory", "PageLinks", "PageNotFound", "PageReading", "PageSource", "PageStore", "PageText", "PageTexts",
    "PageTitles", "PageTree", "PageView", "PersonLine", "PersonView", "Project", "ProjectLine", "PropertyNotFound",
    "PurgeTrash", "Quote", "ReadPage", "RecordedWrites", "RemoveProperty", "RenamePage", "RenamePageNow",
    "ReplaceBlock", "ReplacePage", "ReplaceSection", "RestorePage", "RestoreVersion", "SaveBoard", "SaveMindMap",
    "SaveNotes", "SavePageSource", "SearchMatch", "SearchPages", "SectionNotFound", "SetProperty", "SetTranscript",
    "Span", "SystemClock", "Todo", "TooManyProjects", "TrashEntry", "TrashEntryNotFound", "TypedPages",
    "UpdateAction", "Urgency", "VersionNotFound", "VersionRecorder", "WorkspaceNotFound", "WorkspaceRepository",
    "Workspaces", "Written", "_Folding",
}


def _classes(roots: list[Path]) -> list[str]:
    source = "\n".join(f.read_text(encoding="utf-8") for root in roots for f in sorted(root.rglob("*.py")))
    return re.findall(r"^class (\w+)", source, re.MULTILINE)


def unnamed_classes(ontology: str, roots: list[Path], tolerated: set[str] = ONTOLOGY_TOLERATED) -> list[str]:
    """Les classes absentes de l'ontologie et non tolérées ; les tolérées devenues nommées sont à retirer de la liste."""
    reported: list[str] = []
    for name in sorted(set(_classes(roots))):
        named = re.search(rf"\b{re.escape(name)}\b", ontology) is not None
        if name in tolerated and named:
            reported.append(f"{name} : à retirer de ONTOLOGY_TOLERATED")
        elif name not in tolerated and not named:
            reported.append(name)
    return reported
