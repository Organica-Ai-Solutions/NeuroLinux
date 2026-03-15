"""Test the /ws/agentic hybrid VLA loop — stream all events until TEXT_MESSAGE_CONTENT."""
import asyncio, json, websockets

PI_WS = "ws://192.168.1.163:8000/ws/agentic"

async def test():
    print(f"Connecting to {PI_WS}...")
    async with websockets.connect(PI_WS, ping_interval=30, close_timeout=15,
                                   open_timeout=10) as ws:
        print("Connected. Sending cosmos task...")
        await ws.send(json.dumps({
            "message": "wave hello then pick up the red cube and place it in the bin",
            "execute_arm": True,
            "use_cosmos": True,
        }))

        print("Streaming:")
        print("-" * 60)
        tool_calls = tool_results = thinking = 0
        try:
            async for raw in ws:
                msg = json.loads(raw)
                t = msg.get("type", "?")

                if t == "THINKING_STEP":
                    thinking += 1
                    title = msg.get("title","")
                    content = msg.get("content","")[:80]
                    print(f"  [THINK] {title}: {content}")

                elif t == "TOOL_CALL":
                    tool_calls += 1
                    tool = msg.get("tool","?")
                    args = msg.get("args", {})
                    print(f"  [CALL ] #{tool_calls} {tool} step={args.get('step','')} action={args.get('action','')}")

                elif t == "TOOL_RESULT":
                    tool_results += 1
                    res = str(msg.get("result",""))[:100]
                    reasoning = str(msg.get("reasoning",""))[:50]
                    print(f"  [RSLT ] #{tool_results} {res}")
                    if reasoning:
                        print(f"           {reasoning}")

                elif t in ("TEXT_MESSAGE_CONTENT", "RESPONSE"):
                    content = str(msg.get("content",""))[:200]
                    print(f"\n  [DONE ] {content}")
                    break

                elif t == "AGENT_ACTIVATION":
                    print(f"  [AGNT ] {msg.get('agent_name','?')} activated")

                elif t == "AGENT_DEACTIVATION":
                    pass  # skip

                elif t == "ERROR":
                    print(f"  [ERR  ] {msg}")
                    break

        except websockets.exceptions.ConnectionClosed as e:
            print(f"  Connection closed: {e}")

        print("-" * 60)
        print(f"THINKING: {thinking}  TOOL_CALLS: {tool_calls}  TOOL_RESULTS: {tool_results}")

asyncio.run(test())
