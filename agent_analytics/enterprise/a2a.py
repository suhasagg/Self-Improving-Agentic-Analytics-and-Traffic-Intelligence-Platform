"""Small synchronous A2A 0.3 JSON-RPC message/send subset, no outbound tools."""
import uuid
from .agents import evidence

def respond(payload,report_getter):
    request_id=payload.get("id") if isinstance(payload,dict) else None
    def error(code,message):
        return {"jsonrpc":"2.0","id":request_id,"error":{"code":code,"message":message}}
    if not isinstance(payload,dict) or payload.get("jsonrpc")!="2.0" or not isinstance(request_id,(str,int)):
        return error(-32600,"Invalid request")
    if payload.get("method")!="message/send":return error(-32601,"Method not supported")
    try:
        message=payload["params"]["message"];parts=message["parts"]
        if message.get("role")!="user" or len(parts)!=1 or parts[0] != {"kind":"text","text":"report"}:
            return error(-32602,"Only the literal report request is supported")
    except (KeyError,TypeError,AttributeError):return error(-32602,"Invalid message")
    import json
    return {"jsonrpc":"2.0","id":request_id,"result":{"kind":"message","role":"agent",
            "messageId":str(uuid.uuid4()),"parts":[{"kind":"text","text":json.dumps(evidence(report_getter()))}]}}
