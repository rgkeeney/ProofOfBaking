import pprint as pp



def get_org_members(org):
    members = api.list_organization_members(org)
    member_data = list()
    print(next(members).num_likes)
    for i in members:
        member_data.append(i.__dict__)
    return member_data


############ Does NOT have the links to github, what is num_discussions??#####
def get_user_info(user):
    pp.pprint(api.get_user_overview(user))


def get_user_gh(user):
    from bs4 import BeautifulSoup

    source = requests.get(f"https://huggingface.co/{user}")
    sourcehtml = source.text
    soup = BeautifulSoup(sourcehtml, "html.parser")
    step1 = soup.find(class_="SVELTE_HYDRATER", attrs={"data-target": "UserProfile"})
    step2 = dict(step1.attrs)
    import json

    finaldict = json.loads(step2["data-props"])
    print(finaldict.keys())
    pp.pprint(finaldict)
