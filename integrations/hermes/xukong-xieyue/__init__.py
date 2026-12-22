"""Adapted from the Hermes quickstart, Nous Research, MIT. See LICENSE.hermes."""
import json
import os


def register(ctx):
    # Only the operator configures the pair. No model-supplied filesystem arguments.
    before = os.environ.get("XUKONG_SOURCE_BEFORE")
    after = os.environ.get("XUKONG_SOURCE_AFTER")
    schema = {
        "name": "xieyue_compare",
        "description": "Compare the configured authorized Python versions. Static facts only. "
                       "Report ambiguity and unknown runtime compatibility explicitly.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    }

    def compare_versions(params, **kwargs):
        if params != {} or not all(p and os.path.isabs(p) for p in (before, after)):
            return json.dumps({"error": "requires_configured_source_pair"})
        from .xieyue_source import compare, AnalysisError
        try:
            report = compare(before, after, confirmed=True)
        except (AnalysisError, OSError):
            return json.dumps({"error": "source_not_verified"})
        # Do not return raw source, absolute roots, or an unbounded transcript.
        result = {k: report[k] for k in ("status", "before", "after", "runtime_verified")}
        for key in ("added", "removed", "changed"):
            result[key + "_count"] = len(report[key])
            result[key] = report[key][:10]
        result["truncated"] = any(len(report[k]) > 10 for k in ("added", "removed", "changed"))
        data = json.dumps(result)
        if len(data) > 24000:
            for k in ("added", "removed", "changed"):
                del result[k]
            result["truncated"] = True
            data = json.dumps(result)
        return data

    ctx.register_tool(name="xieyue_compare", toolset="xieyue",
                      schema=schema, handler=compare_versions)
