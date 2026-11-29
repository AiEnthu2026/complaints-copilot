import uuid

from agent.graph import build


def main():
    app = build()
    app.invoke({
        "complaint_id": "C1",
        "narrative": "I paid on time but was charged a late fee.",
        "run_id": str(uuid.uuid4()),
    })


if __name__ == "__main__":
    main()