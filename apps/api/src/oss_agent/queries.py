from oss_agent.domain import Profile
from oss_agent.security import identifier, terms


def plan_queries(profile: Profile) -> dict[str, list[str]]:
    words = terms(profile.request, 8)
    languages = (profile.languages or [profile.language])[:3]
    scopes = ["repo:" + identifier(r, repository=True) for r in profile.repositories]
    if not scopes:
        scopes = ["org:" + identifier(o) for o in profile.organizations] or [""]
    repositories, issues = [], []
    for language in languages:
        for scope in scopes:
            lang = terms(language, 2, filter_stop=False)
            base = f'{words} language:"{lang}" {scope}'.strip()
            stars = (
                f"{profile.min_stars}..{profile.max_stars}"
                if profile.max_stars is not None
                else f">={profile.min_stars}"
            )
            repo = f"{base} is:public archived:false stars:{stars}"
            if not profile.allow_forks:
                repo += " fork:false"
            if profile.updated_since:
                repo += f" pushed:>={profile.updated_since.isoformat()}"
            for topic in profile.interests[:2]:
                cleaned = terms(topic, 1, filter_stop=False)
                if cleaned:
                    repo += " topic:" + cleaned
            issue = f"{base} is:issue is:open is:public"
            if profile.updated_since:
                issue += f" updated:>={profile.updated_since.isoformat()}"
            for label in profile.labels[:2]:
                issue += f' label:"{terms(label, 4, filter_stop=False)}"'
            repositories.append(repo)
            issues.append(issue)
    return {"repositories": repositories[:4], "issues": issues[:4]}
