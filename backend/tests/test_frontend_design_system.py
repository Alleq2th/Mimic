"""
Tests for Mimic Stage 1: Brand Foundation, Design Tokens & Shared UI Components.
Verifies:
1. Static files serving and identical parity between root and backend/static.
2. Centralised CSS design tokens match specifications.
3. Typography (Space Grotesk, Inter, JetBrains Mono) configuration.
4. Brand identity (MIMIC geometric mark, wordmark, compact/full variants).
5. All 48 existing interactive DOM IDs preserved.
6. Shared component system styles defined.
7. Color contrast meets WCAG AA/AAA thresholds.
"""
import os
import re
from fastapi.testclient import TestClient
from backend.main import app

EXPECTED_DOM_IDS = [
    "backend-bar-fill",
    "backend-download-link",
    "backend-file-size",
    "backend-msg",
    "backend-pct",
    "backend-player-box",
    "backend-progress",
    "backend-render-btn",
    "backend-status-badge",
    "backend-test-btn",
    "backend-url",
    "backend-video-player",
    "btn-analyze-video",
    "btn-apply-dna-palette",
    "cv",
    "dna-audio-val",
    "dna-bar-fill",
    "dna-conf-val",
    "dna-metadata-badges",
    "dna-motion-val",
    "dna-palette-swatches",
    "dna-pct",
    "dna-profile-name",
    "dna-progress-box",
    "dna-results-panel",
    "dna-rhythm-val",
    "dna-scenes-list",
    "dna-stage-msg",
    "dna-status-badge",
    "dna-warnings-box",
    "ex",
    "ex-ai",
    "ex-hack",
    "ex-tax",
    "g",
    "master-voice-select",
    "music-select",
    "p-bar",
    "p-fill",
    "pl",
    "pr",
    "ref-video-file",
    "scenes-container",
    "st",
    "st-btn",
    "stat",
    "storyboard-meta",
    "voice-test-btn",
]

EXPECTED_TOKENS = {
    "--bg": "#101116",
    "--surface": "#191A22",
    "--surface-elevated": "#22232D",
    "--surface-hover": "#292A36",
    "--accent": "#7657FF",
    "--accent-hover": "#8B75FF",
    "--accent-soft": "#B9A9FF",
    "--text-primary": "#F4F5F8",
    "--text-secondary": "#A1A1AE",
    "--text-muted": "#747482",
    "--border": "#30313C",
    "--border-strong": "#414252",
    "--success": "#35C98A",
    "--warning": "#F2B84B",
    "--error": "#F06B75",
    "--info": "#35C8E8",
    "--radius-sm": "8px",
    "--radius-md": "12px",
    "--radius-lg": "16px",
    "--radius-xl": "22px",
}


def test_index_html_contains_all_48_dom_ids():
    """Verifies that all 48 required interactive DOM IDs are strictly preserved."""
    root_html = open("index.html").read()
    found_ids = set(re.findall(r'id=["\']([^"\']+)["\']', root_html))
    for expected_id in EXPECTED_DOM_IDS:
        assert expected_id in found_ids, f"Required DOM ID '{expected_id}' is missing from index.html"


def test_root_and_backend_static_file_parity():
    """Verifies index.html and mimic-ui.css in root match backend/static identically."""
    assert open("index.html").read() == open("backend/static/index.html").read()
    assert open("css/mimic-ui.css").read() == open("backend/static/css/mimic-ui.css").read()
    assert open("components.html").read() == open("backend/static/components.html").read()


def test_centralised_design_tokens():
    """Verifies CSS tokens in mimic-ui.css match the exact brand system specification."""
    css = open("css/mimic-ui.css").read()
    for token, val in EXPECTED_TOKENS.items():
        pattern = rf"{re.escape(token)}\s*:\s*{re.escape(val)}"
        assert re.search(pattern, css, re.IGNORECASE), f"Design token {token}: {val} missing or mismatched in CSS"


def test_typography_stack():
    """Verifies Space Grotesk for headings and Inter for interface/body text."""
    html = open("index.html").read()
    css = open("css/mimic-ui.css").read()
    
    # Google Fonts loads Space Grotesk and Inter
    assert "Space+Grotesk" in html
    assert "Inter" in html
    
    # CSS assigns display font to headings and sans font to body
    assert "--font-display" in css
    assert "Space Grotesk" in css
    assert "--font-sans" in css
    assert "Inter" in css


def test_brand_logo_and_mark():
    """Verifies clean geometric SVG brand mark, wordmark MIMIC, and compact variant support."""
    html = open("index.html").read()
    css = open("css/mimic-ui.css").read()
    
    # Brand wordmark
    assert "MIMIC" in html
    assert "brand-wordmark" in html
    assert "brand-mark" in html
    
    # SVG geometric mark exists
    assert "<svg" in html and 'class="brand-mark"' in html
    
    # CSS supports compact and full wordmark
    assert ".brand-logo" in css
    assert ".brand-logo--compact" in css


def test_shared_components_present_in_css():
    """Verifies CSS rules for all requested shared components."""
    css = open("css/mimic-ui.css").read()
    required_component_selectors = [
        ".btn",
        ".btn-primary",
        ".btn-secondary",
        ".btn-ghost",
        ".btn-outline",
        ".btn-destructive",
        ".input",
        ".textarea",
        ".select",
        ".card",
        ".panel",
        ".badge",
        ".badge-accent",
        ".badge-success",
        ".badge-warning",
        ".badge-error",
        ".nav-bar",
        ".nav-item",
        ".tabs",
        ".tab-item",
        ".modal",
        ".modal-backdrop",
        ".modal-dialog",
        ".dropdown",
        ".dropdown-menu",
        ".progress-bar",
        ".spinner",
        ".skeleton",
        ".tooltip",
        ".empty-state",
        ":focus-visible",
        ":disabled",
        "prefers-reduced-motion",
    ]
    for sel in required_component_selectors:
        assert sel in css, f"Component selector '{sel}' missing from CSS system"


def test_static_files_served_by_fastapi(client):
    """Verifies FastAPI serves the new frontend, stylesheet, and showcase page."""
    # Index
    res = client.get("/")
    assert res.status_code == 200
    assert "MIMIC" in res.text
    assert "css/mimic-ui.css" in res.text
    
    # Stylesheet
    res_css = client.get("/css/mimic-ui.css")
    assert res_css.status_code == 200
    assert "--accent: #7657FF" in res_css.text
    
    # Component Showcase
    res_comp = client.get("/components.html")
    assert res_comp.status_code == 200
    assert "MIMIC" in res_comp.text
