"""
pipeline/skills/__init__.py
─────────────────────────────
Public API of the skills package.

Re-exports every skill function so that graph.py (and any other caller)
can keep its existing import:

    from pipeline.skills import (
        run_log_summarizer,
        run_error_classifier,
        run_resource_analyzer,
        run_pattern_detector,
        run_fix_suggester,
        run_report_generator,
    )

To debug or hot-reload a single skill, edit its own module — no other
file needs to change.
"""

from pipeline.skills.log_summarizer   import run_log_summarizer      # noqa: F401
from pipeline.skills.error_classifier  import run_error_classifier    # noqa: F401
from pipeline.skills.resource_analyzer import run_resource_analyzer   # noqa: F401
from pipeline.skills.pattern_detector  import run_pattern_detector    # noqa: F401
from pipeline.skills.fix_suggester     import run_fix_suggester       # noqa: F401
from pipeline.skills.report_generator  import run_report_generator    # noqa: F401

__all__ = [
    "run_log_summarizer",
    "run_error_classifier",
    "run_resource_analyzer",
    "run_pattern_detector",
    "run_fix_suggester",
    "run_report_generator",
]
