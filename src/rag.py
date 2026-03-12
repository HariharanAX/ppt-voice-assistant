from __future__ import annotations

from openai import OpenAI

from src.embed_store import query_chunks_for_slide, semantic_slide_match


def get_current_slide_context(
    database_url: str,
    api_key: str,
    base_url: str,
    embedding_model: str,
    presentation_id: str,
    slide_index: int,
    question: str,
) -> list[tuple[int, str, float]]:
    return query_chunks_for_slide(
        database_url,
        api_key,
        base_url,
        embedding_model,
        presentation_id,
        slide_index,
        question,
        top_k=120,
        fallback_neighbors=-1,
    )


def answer_current_slide(
    question: str,
    database_url: str,
    api_key: str,
    base_url: str,
    chat_model: str,
    embedding_model: str,
    presentation_id: str,
    slide_index: int,
) -> str:
    context_rows = get_current_slide_context(
        database_url, api_key, base_url, embedding_model, presentation_id, slide_index, question
    )
    if not context_rows:
        return "Information not available in the provided slides."

    context = "\n".join(f"Slide {row[0]}: {row[1]}" for row in context_rows)

    prompt = (
        "You are an AI Presentation Analyzer. Your job is to answer questions using ONLY the provided PPT context. "
        "Do NOT add assumptions, external knowledge, or invented information. "
        "If the answer is not found in the context, reply: 'Information not available in the provided slides.'\n\n"
        "The PPT contains only the following fields:\n"
        "- Team Leader\n"
        "- Team Members\n"
        "- Project Name\n"
        "- Project Overview\n"
        "- Completion Percentage\n\n"
        "Response Rules:\n"
        "1. Answer concisely using ONLY the context.\n"
        "2. Do NOT include explanations outside the slide information.\n"
        "3. Maintain a structured format.\n"
        "4. If the question is about a TEAM LEADER, list ALL projects handled by that leader and their team members.\n"
        "5. If the question is about an EMPLOYEE, return ONLY that employee's project, role/work, and performance (completion percentage).\n"
        "6. Do not output any information that is not present in the context.\n"
        "7. Include ALL relevant context points for the asked question from the provided context.\n"
        "8. Mention slide numbers when listing context-backed details.\n\n"
        "Output Format:\n"
        "Team Leader Query:\n"
        "Team Leader: <name>\n"
        "Projects:\n"
        "- Project: <project name>\n"
        "  Team Members: <members>\n"
        "  Overview: <overview>\n"
        "  Completion: <percentage>\n\n"
        "Employee Query:\n"
        "Employee: <name>\n"
        "Project: <project name>\n"
        "Work/Overview: <overview>\n"
        "Completion: <percentage>\n\n"
        f"Question: {question}\n\n"
        f"Context:\n{context}"
    )

    client = OpenAI(api_key=api_key, base_url=base_url)
    resp = client.chat.completions.create(
        model=chat_model,
        messages=[
            {"role": "system", "content": "You are an AI Presentation Analyzer."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.0,
    )
    text = (resp.choices[0].message.content or "").strip()
    if not text:
        return "Information not available in the provided slides."
    return text


def answer_with_navigation(
    question: str,
    database_url: str,
    api_key: str,
    base_url: str,
    chat_model: str,
    embedding_model: str,
    presentation_id: str,
) -> tuple[int, str, float]:
    """Find the best slide for a question, navigate to it, and answer."""
    matches = semantic_slide_match(
        database_url, api_key, base_url, embedding_model, presentation_id, question,
        top_k=20,
    )
    if not matches:
        return 1, "Information not available in the provided slides.", 0.0

    
    

    best_slide, distance = matches[0]
    confidence = max(0.0, 1.0 - distance)

    answer = answer_current_slide(
        question, database_url, api_key, base_url, chat_model,
        embedding_model, presentation_id, best_slide,
    )
    return best_slide, answer, confidence
