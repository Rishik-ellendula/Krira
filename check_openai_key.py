import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

def masked(k: str) -> str:
    if not k:
        return "<not set>"
    if len(k) <= 8:
        return k
    return k[:6] + "..." + k[-4:]

def main():
    key = os.getenv("OPENAI_API_KEY")
    print("OPENAI_API_KEY:", masked(key))

    if not key:
        print("ERROR: OPENAI_API_KEY is not set. Add a .env file with OPENAI_API_KEY=sk-... or set the environment variable.")
        return

    try:
        c = OpenAI(api_key=key)
        models = c.models.list()
        print("Success: authenticated. First few models:")
        for m in (models.data or [])[:5]:
            print(" -", getattr(m, 'id', str(m)))
    except Exception as e:
        print("Error while connecting to OpenAI API:\n ", e)
        print("This could be: invalid API key; key without required access; or a billing/quota error.")

if __name__ == '__main__':
    main()
