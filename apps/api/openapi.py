"""OpenAPI 3.1 description of the implemented local HTTP adapter."""

from __future__ import annotations


def _ref(name: str) -> dict:
    return {"$ref": f"#/components/schemas/{name}"}


def _json_response(schema: dict, description: str = "Successful response") -> dict:
    return {
        "description": description,
        "content": {"application/json": {"schema": schema}},
    }


def _operation(
    summary: str,
    response: dict,
    status: str = "200",
    body: dict | None = None,
    parameters: list | None = None,
    beta_auth: bool = True,
) -> dict:
    value = {
        "summary": summary,
        "responses": {
            status: _json_response(response),
            "422": _json_response(_ref("Error"), "Validation error"),
            "404": _json_response(_ref("Error"), "World, agent or snapshot not found"),
            "409": _json_response(_ref("Error"), "State conflict or snapshot integrity error"),
        },
    }
    if body is not None:
        value["requestBody"] = {
            "required": True,
            "content": {"application/json": {"schema": body}},
        }
    if parameters:
        value["parameters"] = parameters
    if beta_auth:
        value["responses"]["401"] = _json_response(_ref("Error"), "Beta access credentials required")
        value["security"] = [{}, {"betaBasic": []}]
    return value


def spec() -> dict:
    world_id = {"name": "world_id", "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}
    agent_id = {"name": "agent_id", "in": "path", "required": True, "schema": {"type": "string"}}
    snapshot_id = {"name": "snapshot_id", "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}
    empty = {"type": "object", "additionalProperties": False}
    world_list = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": _ref("WorldSummary")}}}
    agent_list = {
        "type": "object", "required": ["items", "total", "limit", "offset"],
        "properties": {
            "items": {"type": "array", "items": _ref("AgentSummary")},
            "total": {"type": "integer"}, "limit": {"type": "integer"}, "offset": {"type": "integer"},
        },
    }
    snapshot_list = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": _ref("Snapshot")}}}
    audit_list = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {"type": "object"}}}}
    base = "/api/v1/worlds/{world_id}"
    paths = {
        "/health": {"get": _operation("Health check", {
            "type": "object", "required": ["status", "storage", "engine_version"],
            "properties": {
                "status": {"const": "ok"}, "storage": {"const": "ok"},
                "engine_version": {"type": "string"},
            },
        }, beta_auth=False)},
        "/api/v1/meta": {"get": _operation("Templates, metric definitions and engine version", {"type": "object"})},
        "/api/v1/worlds": {
            "get": _operation("List persisted worlds", world_list),
            "post": _operation("Validate and create a world", _ref("WorldState"), "201", _ref("WorldConfig")),
        },
        base: {"get": _operation("Read the latest authoritative world state", _ref("WorldState"), parameters=[world_id])},
        f"{base}/agents": {"get": _operation("Search and paginate agent summaries", agent_list, parameters=[
            world_id,
            {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 100, "default": 50}},
            {"name": "offset", "in": "query", "schema": {"type": "integer", "minimum": 0, "default": 0}},
            {"name": "q", "in": "query", "schema": {"type": "string"}},
        ])},
        f"{base}/agents/{{agent_id}}": {"get": _operation("Read an agent with retained decision history", _ref("Agent"), parameters=[world_id, agent_id])},
        f"{base}/start": {"post": _operation("Start automatic ticks", _ref("WorldState"), body=empty, parameters=[world_id])},
        f"{base}/resume": {"post": _operation("Resume automatic ticks", _ref("WorldState"), body=empty, parameters=[world_id])},
        f"{base}/pause": {"post": _operation("Pause automatic ticks", _ref("WorldState"), body=empty, parameters=[world_id])},
        f"{base}/step": {"post": _operation("Advance 1–20 ticks while paused", _ref("WorldState"), body={
            "type": "object", "properties": {"ticks": {"type": "integer", "minimum": 1, "maximum": 20, "default": 1}},
            "additionalProperties": False,
        }, parameters=[world_id])},
        f"{base}/speed": {"post": _operation("Set automatic tick rate", _ref("WorldState"), body={
            "type": "object", "required": ["ticks_per_second"],
            "properties": {"ticks_per_second": {"type": "number", "enum": [0.5, 1, 2, 4, 8]}},
            "additionalProperties": False,
        }, parameters=[world_id])},
        f"{base}/snapshots": {
            "get": _operation("List immutable snapshots", snapshot_list, parameters=[world_id]),
            "post": _operation("Save a checked snapshot", _ref("Snapshot"), "201", {
                "type": "object", "required": ["name"],
                "properties": {"name": {"type": "string", "minLength": 1, "maxLength": 60}},
                "additionalProperties": False,
            }, parameters=[world_id]),
        },
        f"{base}/snapshots/{{snapshot_id}}/restore": {"post": _operation(
            "Restore a snapshot and save a safety checkpoint", _ref("WorldState"),
            body=empty, parameters=[world_id, snapshot_id],
        )},
        f"{base}/audit": {"get": _operation("Recent control-operation audit", audit_list, parameters=[world_id])},
    }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "ORACLE local research API",
            "version": "0.1.0",
            "description": (
                "Implemented first-slice API. Local use has no authentication. "
                "The invited beta requires HTTP Basic credentials over HTTPS; "
                "all invited testers share one demo workspace."
            ),
        },
        "servers": [{"url": "/", "description": "Same-origin local server"}],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "betaBasic": {"type": "http", "scheme": "basic", "description": "Enabled only for the invited beta."},
            },
            "schemas": {
                "WorldConfig": {
                    "type": "object", "required": ["name"],
                    "properties": {
                        "name": {"type": "string", "minLength": 3, "maxLength": 60},
                        "template": {"type": "string", "enum": ["island", "basin", "frontier"], "default": "basin"},
                        "seed": {"type": "integer", "minimum": 1, "maximum": 2147483647, "default": 41027},
                        "population": {"type": "integer", "minimum": 10, "maximum": 500, "default": 120},
                        "width": {"type": "integer", "minimum": 24, "maximum": 80, "default": 48},
                        "height": {"type": "integer", "minimum": 18, "maximum": 60, "default": 32},
                        "water_abundance": {"type": "number", "minimum": 0.2, "maximum": 2},
                        "fertility": {"type": "number", "minimum": 0.2, "maximum": 2},
                        "regrowth_ticks": {"type": "integer", "minimum": 2, "maximum": 15},
                        "need_intensity": {"type": "number", "minimum": 0.5, "maximum": 2},
                    },
                    "additionalProperties": False,
                },
                "AgentSummary": {
                    "type": "object", "required": ["id", "name", "x", "y", "alive", "energy", "hunger", "thirst", "food", "water", "goal", "last_action"],
                    "properties": {
                        "id": {"type": "string"}, "name": {"type": "string"},
                        "x": {"type": "integer"}, "y": {"type": "integer"}, "alive": {"type": "boolean"},
                        "energy": {"type": "integer"}, "hunger": {"type": "integer"}, "thirst": {"type": "integer"},
                        "food": {"type": "integer"}, "water": {"type": "integer"},
                        "goal": {"type": "string"}, "last_action": {"type": "string"},
                    },
                },
                "Agent": {
                    "allOf": [
                        _ref("AgentSummary"),
                        {"type": "object", "required": ["history"], "properties": {
                            "history": {"type": "array", "maxItems": 64, "items": _ref("Decision")},
                        }},
                    ],
                },
                "Decision": {
                    "type": "object", "required": ["tick", "goal", "action", "reason", "before", "after"],
                    "properties": {
                        "tick": {"type": "integer"}, "goal": {"type": "string"},
                        "action": {"type": "string"}, "reason": {"type": "string"},
                        "before": {"type": "object"}, "after": {"type": "object"},
                    },
                },
                "MetricObservation": {
                    "type": "object", "required": ["tick", "population", "food_stock", "water_stock", "mean_energy", "stressed_agents"],
                    "properties": {
                        "tick": {"type": "integer"}, "population": {"type": "integer"},
                        "food_stock": {"type": "integer"}, "water_stock": {"type": "integer"},
                        "mean_energy": {"type": "number"}, "stressed_agents": {"type": "integer"},
                        "moves": {"type": "integer"}, "forages": {"type": "integer"},
                        "water_collections": {"type": "integer"},
                    },
                },
                "WorldState": {
                    "type": "object",
                    "required": ["id", "name", "config", "tick", "status", "speed", "tiles", "settlements", "agents", "metrics", "events", "schema_version", "engine_version", "model_version"],
                    "properties": {
                        "id": {"type": "string", "format": "uuid"}, "name": {"type": "string"},
                        "config": _ref("WorldConfig"), "tick": {"type": "integer"},
                        "status": {"type": "string", "enum": ["paused", "running"]},
                        "speed": {"type": "number"},
                        "tiles": {"type": "array", "items": {"type": "object"}},
                        "settlements": {"type": "array", "items": {"type": "object"}},
                        "agents": {"type": "array", "items": _ref("AgentSummary")},
                        "metrics": {"type": "array", "items": _ref("MetricObservation")},
                        "events": {"type": "array", "items": {"type": "object"}},
                        "schema_version": {"type": "integer"},
                        "engine_version": {"type": "string"},
                        "model_version": {"type": "string"},
                    },
                },
                "WorldSummary": {
                    "type": "object", "required": ["id", "name", "tick", "status", "latest_metrics"],
                    "properties": {
                        "id": {"type": "string", "format": "uuid"}, "name": {"type": "string"},
                        "tick": {"type": "integer"}, "status": {"type": "string"},
                        "latest_metrics": _ref("MetricObservation"),
                    },
                },
                "Snapshot": {
                    "type": "object", "required": ["id", "world_id", "name", "tick", "engine_version", "content_hash", "created_at"],
                    "properties": {
                        "id": {"type": "string", "format": "uuid"},
                        "world_id": {"type": "string", "format": "uuid"},
                        "name": {"type": "string"}, "tick": {"type": "integer"},
                        "engine_version": {"type": "string"},
                        "content_hash": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "created_at": {"type": "string", "format": "date-time"},
                    },
                },
                "Error": {
                    "type": "object", "required": ["error"], "properties": {
                        "error": {
                            "type": "object", "required": ["code", "message", "details"],
                            "properties": {
                                "code": {"type": "string"}, "message": {"type": "string"},
                                "details": {"type": "object"},
                            },
                        },
                    },
                },
            },
        },
    }

