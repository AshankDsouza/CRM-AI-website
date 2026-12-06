

The code will run against some other model server, so configuration of the AI through these environment variables should be done, don't hardcode a provider or a model:

LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=llama3.1
LLM_API_KEY=not-needed-for-local

Any server that speaks the OpenAI Chat Completions API must work. You don't need a paid account: Ollama and LM Studio run models locally for free.

The features:
1. In the single claims page where a single claim's details are shown we need to display an AI summary which summarizes the claim. We can have it under a separate component. For our implementation, for now, we will use ollama. In the call to ollama please make sure not to disclose any details that could identify the claim. No identifying information should be disclosed. I think this is a good source for how to call ollama: https://docs.ollama.com/capabilities/tool-calling#python. please keep in mind to adhere to OpenAI Chat Completions API. 
2. For the payments page, we need a "AI-written narrative of the dashboard". We can give context by removing all the identification of payments(any data field which can identify the payer or payee should be stripped before feeding the LLM).