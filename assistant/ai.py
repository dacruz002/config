from langchain_ollama import ChatOllama

llm = ChatOllama(model="llama3.2:1b")

def ask_ai(message):
    response = llm.invoke(message)
    return response.content