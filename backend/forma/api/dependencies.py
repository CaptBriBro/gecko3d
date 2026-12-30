"""FastAPI adapters: inject application services without constructing them in routes."""
from typing import Annotated
from fastapi import Depends, Request
from ..core.container import Services


def get_services(request: Request) -> Services:
    return request.app.state.services


def get_projects(s: Annotated[Services, Depends(get_services)]):
    return s.projects


def get_catalog(s: Annotated[Services, Depends(get_services)]):
    return s.catalog


def get_datasheets(s: Annotated[Services, Depends(get_services)]):
    return s.datasheets


def get_circuits(s: Annotated[Services, Depends(get_services)]):
    return s.circuits


def get_enclosures(s: Annotated[Services, Depends(get_services)]):
    return s.enclosures


def get_cad(s: Annotated[Services, Depends(get_services)]):
    return s.cad


def get_design(s: Annotated[Services, Depends(get_services)]):
    return s.design

def get_assembly(s: Annotated[Services, Depends(get_services)]):
    return s.assembly

def get_providers(s: Annotated[Services, Depends(get_services)]):
    return s.providers


def get_layout(s: Annotated[Services, Depends(get_services)]):
    return s.layout


def get_schematic(s: Annotated[Services, Depends(get_services)]):
    return s.schematic

def get_manufacturing(s: Annotated[Services, Depends(get_services)]):
    return s.manufacturing


def get_library(s: Annotated[Services, Depends(get_services)]):return s.library


def get_assistant(s: Annotated[Services, Depends(get_services)]):return s.assistant


def get_builder(s: Annotated[Services, Depends(get_services)]):return s.builder
def get_archive(s: Annotated[Services, Depends(get_services)]):return s.archive


def get_placement(s: Annotated[Services, Depends(get_services)]):return s.placement

def get_mechanical(s: Annotated[Services, Depends(get_services)]):return s.mechanical
def get_joints(s: Annotated[Services, Depends(get_services)]):return s.joints

def get_templates(s: Annotated[Services, Depends(get_services)]):return s.templates


def get_firmware(s: Annotated[Services, Depends(get_services)]):
    return s.firmware
