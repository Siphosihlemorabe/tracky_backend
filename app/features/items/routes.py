"""Item and Today routes. Thin: parse, call one service function, render."""

from fastapi import APIRouter

router = APIRouter(tags=["items"])
