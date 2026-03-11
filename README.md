# Anki Card Generator

Extract Anki flashcards from your ChatGPT conversation history using GPT-5.4.

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file with your OpenAI API key:
```
OPENAI_API_KEY=sk-proj-...
```

## Usage

### 1. Export your ChatGPT data
Go to ChatGPT → Settings → Data Controls → Export Data. You'll get an email with a zip file containing `conversations.json`.

### 2. Extract candidate cards
```bash
python main.py extract data/conversations.json
```

### 3. Review cards
```bash
python main.py review
```

### 4. Export approved cards
```bash
python main.py export -o my_cards.csv
```

Import the CSV into Anki: File → Import, select the file, set separator to Tab.

### Check stats
```bash
python main.py stats
```
