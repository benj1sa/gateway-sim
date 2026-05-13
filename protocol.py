import json
import uuid

def make_request(method, params=None):
    return json.dumps({
        "method": method,
        "id": str(uuid.uuid4()),
        "params": params or {}
    })

def make_response(request_id, result=None, error=None):
    if error:
        return json.dumps({"id": request_id, "status": "error", "error": error})
    return json.dumps({"id": request_id, "status": "ok", "result": result or {}})

def parse(raw):
    return json.loads(raw)

# # Every message, in both directions, looks like this:
# {
#     "method": "get" | "set" | "event" | "allocate" | "release",  # what kind of request
#     "id": "uuid-string",        # unique ID so you can match responses to requests
#     "params": { ... }           # method-specific payload — always a dict, never flat
# }

# # Every response, always:
# {
#     "id": "uuid-string",        # same ID as the request
#     "status": "ok" | "error",
#     "result": { ... }           # method-specific result — always a dict
#     "error": "message"          # only present if status == "error"
# }