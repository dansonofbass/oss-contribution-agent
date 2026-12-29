from oss_agent.domain import Profile, PublicIssueReader, Report


async def discover(profile: Profile, github: PublicIssueReader) -> Report:
    candidates, caveats = await github.search(profile)
    return Report(candidates=candidates, caveats=caveats)
