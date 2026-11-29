import uuid

from agent.graph import build


def main():
    app = build()
    app.invoke({
        "complaint_id": "C1",
        "narrative": "I paid my credit card bill in full before the due date, but the bank still "
                     "charged me a late fee and interest. They refused to reverse it when I called.",
        "company": "SYNCHRONY FINANCIAL",
        "run_id": str(uuid.uuid4()),
    })


if __name__ == "__main__":
    main()