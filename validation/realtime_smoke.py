import sys, time, json, base64, io
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from lightman.stream_hub import hub


def run():
    import av

    status, info = hub.call("start", dict(demo=True))
    assert status == 201
    begin = time.monotonic()
    seen = set()
    try:
        while time.monotonic() - begin < 100:
            time.sleep(0.25)
            status, d = hub.call("state", info)
            assert status == 200 and not d.get("error"), d.get("error")
            if d["phase"] not in seen:
                print(d["phase"], round(time.monotonic() - begin, 1), flush=True)
            seen.add(d["phase"])
            if d.get("released"):
                break
        print(
            {
                k: d.get(k)
                for k in ("frames", "blocks", "missed", "rate", "asr", "av", "delayed")
            },
            len(d["turns"]),
            len(d["events"]),
            flush=True,
        )
        then = time.monotonic()
        status, reply = hub.call("review", info)
        assert "page" in reply, reply.get("error")
        data = json.loads(reply["page"].split("const data=")[1].split(";\nconst $=")[0])
        print(
            "review",
            round(time.monotonic() - then, 1),
            len(data["turns"]),
            data["video"],
            data["warnings"],
            flush=True,
        )
        with av.open(
            io.BytesIO(base64.b64decode(data["sound"].split(",")[1]))
        ) as media:
            media_ok = len(media.streams.audio) == len(media.streams.video) == 1
            print(
                "encoded",
                media.duration,
                av.time_base,
                len(media.streams.audio),
                len(media.streams.video),
                sum(1 for _ in media.decode(video=0)),
            )
        assert (
            media_ok
            and data["turns"]
            and d["released"]
            and not d["missed"]
            and not d["delayed"]
        )
        print(
            json.dumps(
                dict(
                    test="public clip at media rate",
                    model=data["live_model"],
                    flagged=sum(bool(t.get("uncertain")) for t in data["turns"]),
                    stats={
                        k: d.get(k)
                        for k in (
                            "frames",
                            "blocks",
                            "missed",
                            "rate",
                            "asr",
                            "av",
                            "delayed",
                        )
                    },
                    duration_ms=data["duration"],
                    turns=len(data["turns"]),
                    video=data["video"],
                    events=len(data["scope"]["events"]),
                    warnings=data["warnings"],
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        hub.close()


if __name__ == "__main__":
    run()
