"""Installed0.169.0 approval decisions; no implicit or persistent grants."""


def approval_response(method, params, allow):
    if method in (
        "item/commandExecution/requestApproval",
        "item/fileChange/requestApproval",
    ):
        decisions = params.get("availableDecisions")
        if allow and decisions is not None and "accept" not in decisions:
            raise ValueError("This request does not offer a one-time approval")
        return {"decision": "accept" if allow else "decline"}
    if method == "item/permissions/requestApproval":
        return {"permissions": params["permissions"] if allow else {}, "scope": "turn"}
    if method == "mcpServer/elicitation/request":
        if allow:
            raise ValueError(
                "Structured MCP form input is not implemented; cancel request"
            )
        return {"action": "decline", "content": None}
    raise ValueError("Unsupported interactive request; no permission granted")
