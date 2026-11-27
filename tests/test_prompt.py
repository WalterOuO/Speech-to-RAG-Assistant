from app.services.prompt import build_prompt, NO_ANSWER


def test_build_prompt_content():
    context = "The sky is blue."
    question = "What color is the sky?"
    prompt = build_prompt(context, question)
    assert context in prompt
    assert question in prompt
    assert "Document QA System" in prompt


def test_build_prompt_keeps_grounding_rules():
    prompt = build_prompt("ctx", "q")
    assert "only" in prompt.lower() and "context" in prompt.lower()
    assert "external knowledge" in prompt
    assert "multiple" in prompt
    assert "reasoning" in prompt
    assert NO_ANSWER in prompt
    assert NO_ANSWER == "The answer cannot be found in the documents."


def test_build_prompt_empty():
    prompt = build_prompt("", "")
    assert "Context:" in prompt
    assert "Question:" in prompt
    assert "Answer:" in prompt
