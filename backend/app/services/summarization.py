from app.services.meeting_intelligence import (
    insights_to_summary_dict,
    run_meeting_analysis,
)


async def summarize_transcript(transcript: str) -> dict:
    """Generate a SummaryOut-compatible meeting summary via vidscen_core and Mistral."""
    insights = await run_meeting_analysis(transcript)
    return insights_to_summary_dict(insights)
