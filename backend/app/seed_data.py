SEED_DOCUMENTS = [
    {
        "title": "Routing OpenAI and Llama 3.3",
        "source": "starter-library",
        "content": (
            "The research copilot routes each specialist to a model. Research turns go to Llama 3.3 "
            "when its OpenAI-compatible endpoint is reachable, because those turns are retrieval-heavy "
            "and can stay on the local model. Planning and writing go to OpenAI, which follows long "
            "instructions and holds the shape of a draft. In auto mode, a single live provider handles "
            "every agent. If neither OpenAI nor Llama is configured, the copilot returns semantic-memory "
            "passages and says that no language model is configured. Set ROUTING_MODE to openai or llama "
            "to force one provider. Llama 3.3 is served through LLAMA_BASE_URL, and the OpenAI chat model "
            "is OPENAI_MODEL."
        ),
    },
    {
        "title": "ChromaDB long-term memory",
        "source": "starter-library",
        "content": (
            "Long-term memory is a ChromaDB collection. Each saved document is split into overlapping "
            "chunks, embedded, and stored with its title and source. Before an agent answers, the "
            "orchestrator runs semantic search and places the top passages in the prompt. During a turn "
            "the research agent can call search_memory with a sharper query, or save_note to write a "
            "finding back into memory for later sessions. PostgreSQL stores the original document text "
            "and the chat transcript. ChromaDB stores the vectors. Deleting a document removes its row "
            "and its chunks, so later retrieval cannot cite it."
        ),
    },
    {
        "title": "Research, planning, and writing agents",
        "source": "starter-library",
        "content": (
            "Three specialists share a turn. The research agent writes findings, evidence, and gaps, and "
            "it cites only retrieved passages. The planning agent turns the goal into an objective, phases, "
            "tasks, and risks. The writing agent drafts the deliverable in markdown and closes with the "
            "sources that actually appeared in context. The orchestrator picks one or more of these tasks "
            "from the user message. On a new topic it runs research before planning or writing, then passes "
            "each agent's output to the next. Tool calling is limited to search_memory and save_note."
        ),
    },
    {
        "title": "One-week copilot evaluation",
        "source": "starter-library",
        "content": (
            "A one-week evaluation can stay small. On day 1, ingest a fixed corpus and record retrieval "
            "hits for ten questions. On days 2 and 3, compare Llama 3.3 and OpenAI on the same research "
            "prompts and note grounding errors. On days 4 and 5, review plans and drafts for structure, "
            "unsupported claims, and whether citations match retrieved passages. On the last day, write a "
            "short decision: which model should handle research, and which should handle planning and "
            "writing. Keep a log of prompt, model, retrieved titles, and a pass or fail for grounding."
        ),
    },
]
