from fastapi import APIRouter, WebSocket

router = APIRouter(tags=["browser-gateway"])


@router.websocket("/ws/browser/{session_id}")
async def browser_gateway_ws(websocket: WebSocket, session_id: str):
    from app.services.browser_gateway import handle_gateway_websocket
    await handle_gateway_websocket(websocket, session_id)
