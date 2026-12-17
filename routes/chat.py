from flask import Blueprint, current_app, jsonify, request

from services import CareerChatService
from utils.decorators import get_current_student

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle SkillVista AI assistant chat messages grounded in student/catalog data."""
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "") if isinstance(payload, dict) else ""
    history = payload.get("history", []) if isinstance(payload, dict) else []

    student = get_current_student()
    try:
        result = CareerChatService.reply(
            message=str(message),
            history=history if isinstance(history, list) else [],
            student=student,
            config=current_app.config,
        )
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    return (
        jsonify(
            {
                "success": True,
                "reply": result["reply"],
                "mode": result["mode"],
                "engine_label": result["engine_label"],
                "suggestions": result["suggestions"],
                "links": result["links"],
            }
        ),
        200,
    )
