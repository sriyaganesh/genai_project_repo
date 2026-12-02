"""Simple command-line chatbot powered by a local Ollama model.

Usage:
    python app.py                 # uses the default model
    python app.py --model qwen3:4b

Commands inside the chat:
    /reset  - clear the conversation history
    /exit   - quit (also: exit, quit, Ctrl+C)
"""

import argparse

import ollama

DEFAULT_MODEL = "qwen2.5:latest"
SYSTEM_PROMPT = "You are a helpful, friendly assistant. Keep answers clear and concise."


def chat_loop(model: str) -> None:
    history = [{"role": "system", "content": SYSTEM_PROMPT}]
    print(f"Chatbot ready (model: {model}). Type /exit to quit, /reset to clear history.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in {"/exit", "exit", "quit"}:
            print("Goodbye!")
            break
        if user_input.lower() == "/reset":
            history = history[:1]
            print("History cleared.\n")
            continue

        history.append({"role": "user", "content": user_input})

        print("Bot: ", end="", flush=True)
        reply = ""
        try:
            for chunk in ollama.chat(model=model, messages=history, stream=True):
                piece = chunk["message"]["content"]
                reply += piece
                print(piece, end="", flush=True)
        except ollama.ResponseError as e:
            print(f"\n[Ollama error] {e.error}")
            history.pop()
            continue
        except Exception as e:  # e.g. Ollama server not running
            print(f"\n[Error] {e}\nIs the Ollama server running? Try: ollama serve")
            history.pop()
            continue

        print("\n")
        history.append({"role": "assistant", "content": reply})


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple Ollama chatbot")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model name")
    args = parser.parse_args()
    chat_loop(args.model)


if __name__ == "__main__":
    main()
