"""Shared UI helpers for the patient and staff apps: API client, prototype banner, styling."""
from __future__ import annotations

import os
from datetime import datetime

import requests
import streamlit as st

API = os.environ.get("SECRETARY_API_URL", "http://127.0.0.1:8000")

CSS = """
<style>
.block-container {padding-top: 1.2rem; max-width: 1200px;}
.proto-banner {background:#fff4e5; border:1px solid #f5c26b; color:#7a4b00; padding:.45rem .8rem; border-radius:8px;
  font-size:.86rem; margin-bottom:.8rem;}
.proto-banner b {color:#a33b00;}
.emergency-box {background:#fde8e8; border:2px solid #d92d20; color:#7a1010; padding:.8rem 1rem; border-radius:10px;
  margin:.4rem 0 1rem 0;}
.card {border:1px solid #e3e8ef; border-radius:10px; padding:.8rem 1rem; margin-bottom:.6rem; background:#fff;}
.card h4 {margin:0 0 .2rem 0; font-size:1.02rem;}
.muted {color:#667085; font-size:.88rem;}
.pill {display:inline-block; padding:.08rem .55rem; border-radius:999px; font-size:.78rem; font-weight:600;}
.pill-booked {background:#e0eaff; color:#1d3fae;} .pill-checked_in {background:#fef0c7; color:#93370d;}
.pill-completed {background:#d1fadf; color:#05603a;} .pill-no_show {background:#fee4e2; color:#912018;}
.pill-cancelled {background:#f2f4f7; color:#475467;} .pill-urgent {background:#d92d20; color:#fff;}
.pill-high {background:#f79009; color:#fff;} .pill-normal {background:#e4e7ec; color:#344054;}
.rtl, .rtl p, .rtl li, .rtl label, .rtl h1, .rtl h2, .rtl h3, .rtl div[data-testid="stMarkdownContainer"] {direction: rtl;
  text-align: right;}
</style>
"""


def setup(title: str, icon: str = "🫒") -> None:
    st.set_page_config(page_title=title, page_icon=icon, layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)


def banner(text: str) -> None:
    st.markdown(f'<div class="proto-banner">{text}</div>', unsafe_allow_html=True)


def rtl(on: bool) -> None:
    if on:
        st.markdown("<style>section.main, .stMain, [data-testid='stSidebar'] {direction: rtl; text-align: right;}"
                    "</style>", unsafe_allow_html=True)


class ApiError(Exception):
    def __init__(self, status: int, detail):
        self.status, self.detail = status, detail
        msg = detail.get("message") if isinstance(detail, dict) else detail
        super().__init__(str(msg))


def api(method: str, path: str, *, json=None, params=None, token: str | None = None, timeout: float = 30):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        r = requests.request(method, API + path, json=json, params=params, headers=headers, timeout=timeout)
    except requests.ConnectionError as exc:
        raise ApiError(0, "The server is not reachable — start it with: python run.py") from exc
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text
        if isinstance(detail, list):  # pydantic validation error
            detail = "; ".join(f"{'.'.join(str(x) for x in d.get('loc', [])[1:])}: {d.get('msg')}" for d in detail)
        raise ApiError(r.status_code, detail)
    return r.json()


def fmt_dt(iso: str, with_day: bool = True) -> str:
    d = datetime.fromisoformat(iso)
    return d.strftime("%a %d/%m/%Y %H:%M") if with_day else d.strftime("%H:%M")


def pill(text: str, kind: str) -> str:
    return f'<span class="pill pill-{kind}">{text}</span>'
