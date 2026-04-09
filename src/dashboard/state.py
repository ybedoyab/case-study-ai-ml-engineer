"""
Singleton service factories for the Streamlit dashboard.

@st.cache_resource ensures each service is instantiated exactly once per
app process — equivalent to a module-level singleton but Streamlit-aware.
Pages import from here to avoid circular imports and to share the same
service instances without passing them through function arguments.
"""
from __future__ import annotations

import streamlit as st

from src.config import ANTHROPIC_API_KEY, DB_PATH, MODEL, SEED_DATA_PATH
from src.db.setup import init_db
from src.llm.client import LLMClient
from src.repositories.coaching_repository import CoachingRepository
from src.repositories.evaluation_repository import EvaluationRepository
from src.repositories.transcript_repository import TranscriptRepository
from src.services.coaching_service import CoachingService
from src.services.data_generator import SyntheticDataService
from src.services.qa_engine import QAEvaluationService


@st.cache_resource
def get_db():
    return init_db(DB_PATH)


@st.cache_resource
def get_llm():
    return LLMClient(api_key=ANTHROPIC_API_KEY, model=MODEL)


@st.cache_resource
def get_eval_repo() -> EvaluationRepository:
    return EvaluationRepository(get_db())


@st.cache_resource
def get_transcript_repo() -> TranscriptRepository:
    return TranscriptRepository(SEED_DATA_PATH)


@st.cache_resource
def get_coaching_repo() -> CoachingRepository:
    return CoachingRepository(get_db())


@st.cache_resource
def get_qa_service() -> QAEvaluationService:
    return QAEvaluationService(llm=get_llm(), repo=get_eval_repo())


@st.cache_resource
def get_coaching_service() -> CoachingService:
    return CoachingService(
        llm=get_llm(),
        eval_repo=get_eval_repo(),
        coaching_repo=get_coaching_repo(),
    )


@st.cache_resource
def get_data_service() -> SyntheticDataService:
    return SyntheticDataService(llm=get_llm(), transcript_repo=get_transcript_repo())
