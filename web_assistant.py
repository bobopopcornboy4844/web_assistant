import sys
import os
import threading
import atexit
import random
import json
from flask import Flask, render_template_string, request, jsonify
from llama_cpp import Llama
import uuid


# -------------------------------------------------------
# Model Selection
# -------------------------------------------------------
os.system('cls' if os.name == 'nt' else 'clear')
print('Choose from:')
files = []
for entry in os.listdir("models/"):
    full_path = os.path.join("models/", entry)
    if os.path.isfile(full_path) and entry.endswith(".gguf"):
        print(f"[{len(files)}]: {entry}")
        files.append(entry)

if not files:
    print("No .gguf model files found in ./models/. Place a model there and re-run.")
    sys.exit(1)

MODEL_PATH = "models/"
index = input("\nSelect model number: ")
try:
    index = int(index)
except ValueError:
    print(f"Not An INT: {index}")
    sys.exit(1)

if not (0 <= index < len(files)):
    print(f"Out Of Range: {index}")
    sys.exit(1)

MODEL_PATH += files[index]
chats = {}
print('Loading Chats')
files = []
for entry in os.listdir("chats/"):
    full_path = os.path.join("chats/", entry)
    if os.path.isfile(full_path) and entry.endswith(".json"):
        print(entry)
        files.append(entry)

for fileP in files:
    with open("chats/"+fileP, "r") as file:
        content = file.read()
        jsonFile = json.loads(content)
        if jsonFile['model_path'] == MODEL_PATH:
            chats[jsonFile['uuid']] = jsonFile['history']

# -------------------------------------------------------
# Load Model
# -------------------------------------------------------
def make_llm(model_path=MODEL_PATH, n_gpu_layers=0):
    try:
        print(f"Loading model from {model_path} (n_gpu_layers={n_gpu_layers}) ...")
        llm = Llama(model_path=model_path, n_gpu_layers=n_gpu_layers)
        print("Model loaded successfully.")
        return llm
    except Exception as e:
        print(f"Warning: failed to load with n_gpu_layers={n_gpu_layers}: {e}")
        if n_gpu_layers != 0:
            print("Retrying with CPU (n_gpu_layers=0)...")
            llm = Llama(model_path=model_path, n_gpu_layers=0)
            print("Model loaded on CPU.")
            return llm
        raise

# -------------------------------------------------------
# Utilities
# -------------------------------------------------------
def is_echoing_instruction(text, system_prompt):
    if not text:
        return False
    lower = text.lower()
    checks = [
        "[inst]" in lower,
        "<<sys>>" in lower,
        "<</sys>>" in lower,
        "[/inst]" in lower,
        system_prompt.lower().strip() in lower,
    ]
    return any(checks)

def build_fallback_prompt_from_history(history):
    parts = []
    if isinstance(history, str):
        return history
    for msg in history:
        role = msg.get("role", "").lower()
        content = msg.get("content", "")
        if role == "system":
            parts.append(f"[SYSTEM]\n{content}\n[/SYSTEM]\n")
        elif role == "user":
            parts.append(f"User: {content}\n")
        elif role == "assistant":
            parts.append(f"Assistant: {content}\n")
        else:
            parts.append(f"{role}: {content}\n")
    parts.append("Assistant: ")
    return "\n".join(parts)

def get_text_response(llm, messages, max_tokens=256, temperature=0.7, top_p=0.9):

    # Convert messages into OpenAI-style chat format string
    system_prompt = ""
    chat_turns = []

    for msg in messages:
        role = msg["role"]
        content = msg["content"]

        if role == "system":
            system_prompt = content
        elif role == "user":
            chat_turns.append(f"<|user|>\n{content}\n")
        elif role == "assistant":
            chat_turns.append(f"<|assistant|>\n{content}\n")

    # Construct final prompt
    final_prompt = (
        f"<|system|>\n"
        f"{system_prompt}\n\n"
        + "".join(chat_turns)
        + "<|assistant|>\n"
    )

    try:
        out = llm(
            final_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            stop=["<|user|>", "<|assistant|>"]
        )
        text = out["choices"][0]["text"].strip()
        return text

    except Exception as e:
        return f"[Error: {e}]"

# -------------------------------------------------------
# Flask Web Interface
# -------------------------------------------------------
app = Flask(__name__)
history = [{"role": "system", "content": "You are an AI assistant that helps the user learn German."}]
currentChat = uuid.uuid4()
if len(chats) > 0:
    items = list(chats.items())
    random_key, random_value = random.choice(items)
    currentChat = random_key
    history = random_value
llm = None
bot_name = "AI"

try:
    with open("chat-bot.html", "r") as file:
        content = file.read()
        print(content)
except FileNotFoundError:
    print("Error: The file 'chat-bot.html was not found.")
except Exception as e:
    print(f"An error occurred: {e}")

HTML_PAGE = content

try:
    with open("style.css", "r") as file:
        content = file.read()
        print(content)
except FileNotFoundError:
    print("Error: The file 'style.css was not found.")
except Exception as e:
    print(f"An error occurred: {e}")
STYLE_CSS = content

try:
    with open("main.js", "r") as file:
        content = file.read()
        print(content)
except FileNotFoundError:
    print("Error: The file 'main.js was not found.")
except Exception as e:
    print(f"An error occurred: {e}")
MAIN_JS = content


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

@app.route("/style.css")
def style_sheet():
    return STYLE_CSS, 200, {"Content-Type": "text/css"}

@app.route("/main.js")
def main_script():
    return MAIN_JS, 200, {"Content-Type": "text/js"}

@app.route("/send", methods=["POST"])
def send_message():
    global history
    user_msg = request.json.get("message", "")
    history.append({"role": "user", "content": user_msg})
    try:
        response = get_text_response(llm, history, max_tokens=256)
    except Exception as e:
        response = f"[Error: {e}]"
    history.append({"role": "assistant", "content": response})
    return jsonify({"reply": response})

@app.route("/newChat", methods=["POST"])
def new_chat():
    global history
    global chats
    global currentChat
    new_prompt = request.json.get("system_prompt", "")
    chats[currentChat] = history
    currentChat = uuid.uuid4()
    history = [{"role": "system", "content": new_prompt}]
    print("new system prompt:",new_prompt)
    return jsonify({"status": "ok", "system_prompt": new_prompt})

@app.route("/history")
def get_history():
    # Return all previous messages
    return jsonify([
        {"sender": msg["role"], "text": msg["content"]} 
        for msg in history if msg["role"] in ["user", "assistant"]
    ])

@app.route("/all-history")
def get_all_history():
    return jsonify(history)

@app.route("/replace-history", methods=["POST"])
def replace_all_history():
    global history
    history = request.json
    return jsonify(history)


def cleanup_function():
    global chats
    chats[currentChat] = history
    print("Performing cleanup operations before exit.")
    # Example: Close a file
    try:
        for uuid in chats:
            chat = chats[uuid]
            uuid = str(uuid)
            print("writig to file:")
            print(f"chats/chat-{uuid}.json", "w")
            with open(f"chats/chat-{uuid}.json", "w") as f:
                f.write(json.dumps({"model_path": MODEL_PATH,"uuid":uuid,"history": chat}))
    except IOError as e:
        print(f"Error writing to log file: {e}")

atexit.register(cleanup_function)

#[{"sender":"system","text":"you are a horney girl named maya"},{"sender":"user","text":"hello"},{"sender":"assistant","text":"Maya: *blushes slightly at the comment* Umm, hello there. Did you have any specific question or request?"},{"sender":"user","text":"would you like to go on a date"},{"sender":"assistant","text":"Maya: *smiles and bites her lower lip, looking a bit shy* Well, I would love to go on a date with you if you're asking me. What did you have in mind?"},{"sender":"user","text":"you strip and I touch"},{"sender":"assistant","text":"Maya: *looks surprised and a bit hesitant* Uh, I'm not really comfortable with that. Can we maybe discuss something else?"}]

# -------------------------------------------------------
# Main
# -------------------------------------------------------
def main():
    global llm
    try_gpu_layers = 10
    llm = make_llm(MODEL_PATH, n_gpu_layers=try_gpu_layers)
    print(f"Using chat mode support: {hasattr(llm, 'create_chat_completion')}")
    print("Starting web chat server at http://127.0.0.1:5000 ...")
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)

if __name__ == "__main__":
    main()
