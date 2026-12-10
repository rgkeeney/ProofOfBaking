import argparse
import csv
import json
import os
import re
import time
from datetime import datetime

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import DiscussionComment, HfApi
from huggingface_hub.errors import HFValidationError
from huggingface_hub.utils import HfHubHTTPError
from tqdm import tqdm

load_dotenv()
api = HfApi(token=os.getenv("HF_TOKEN"))

# ratelimitcounter=int
# I'd prefer not to do this but I don't want to rewrite to be able to have the correct headers on a file even if the first entry is empty
global headers
headers = [
    "type",
    "created_at",
    "content",
    "edited",
    "hidden",
    "comment_id",
    "createdAt",
    "numEdits",
    "identifiedLanguage",
    "editors",
    "reactions",
    "isReport",
    "_id",
    "fullname",
    "name",
    "isPro",
    "isHf",
    "isHfAdmin",
    "isMod",
    "followerCount",
    "isOwner",
    "isOrgMember",
    "repo_id",
    "title",
    "status",
    "discussion_id",
    "is_pull_request",
    "original_author",
    "url",
]

def get_repo_posts(repo_name, dump_path, weird_path):

    global ratelimitcounter
    postnum = 1
    postlist = []
    while True:
        if ratelimitcounter <= 5:
            time.sleep(300)
            ratelimitcounter = args.ratelimit
        try:
            fulldiscussion = api.get_discussion_details(
                repo_id=repo_name,
                repo_type="model",
                discussion_num=postnum,
                token=os.getenv("HF_TOKEN"),
            )
            ratelimitcounter -= 1
            # info shared between comments in the same thread
            infodict = {
                "repo_id": fulldiscussion.repo_id,
                "title": fulldiscussion.title,
                "status": fulldiscussion.status,
                "discussion_id": postnum,
                "is_pull_request": fulldiscussion.is_pull_request,
                "original_author": fulldiscussion.author,
                "url": fulldiscussion.url,
            }
            # author, comment_id, create time, rawtext, language
            commentnum = 1
            for event in fulldiscussion.events:
                if type(event) is DiscussionComment:
                    commentdict = event.__dict__
                    commentdict["comment_id"] = commentnum
                    # the amount of nested dicts is evil
                    commentdict.update(commentdict["_event"])
                    commentdict.update(commentdict["_event"]["data"])
                    if commentdict["author"] == "deleted":
                        commentdict["name"] = commentdict["author"]
                    else:
                        authordict = commentdict["author"].copy()
                        authordict.pop("type")
                        commentdict.update(authordict)
                        commentdict.pop("_id")
                        commentdict.pop("avatarUrl")
                    commentdict.pop("author")
                    commentdict.pop("latest")
                    commentdict.pop("_event")
                    commentdict.pop("id")
                    commentdict.pop("editorAvatarUrls")
                    commentdict.pop("data")
                    # will want this back for more detailed analysis?
                    if "relatedEventId" in commentdict:
                        commentdict.pop("relatedEventId")
                    if commentdict["hidden"] == True:
                        commentdict.pop("hiddenBy")
                        commentdict.pop("hiddenReason", None)
                    commentdict.update(infodict)
                    # dump strange returns with mystery oauth
                    # TODO: rewrite this to not be godawful ugly
                    commentdict.pop("isUserFollowing", " ")
                    commentdict.pop("oauthApp", " ")
                    commentdict.pop("primaryOrg", " ")
                    if len(set(commentdict.keys()).difference(headers)) > 0:
                        with open(weird_path, "a") as f:
                            try:
                                print("weirdness at model ", repo_name)
                                print(
                                    f"keys in comment but not headers: {set(commentdict.keys()) - set(headers)}"
                                )
                                commentdict["created_at"] = str(
                                    commentdict["created_at"]
                                )
                                json.dump(commentdict, f)
                            except Exception as e:
                                print(f"error {e} at model {repo_name}")

                    else:
                        with open(dump_path, "a", newline="", encoding="utf-8") as f:
                            try:
                                writer = csv.DictWriter(f, fieldnames=headers)
                                writer.writerow(commentdict)
                            except Exception as e:
                                print("error: ", e)
                    # postlist.append(commentdict)
                    commentnum += 1

                ratelimitcounter -= 1

            postnum += 1

        except HfHubHTTPError as e:
            ratelimitcounter -= 1
            if e.response.status_code == 404 or e.response.status_code == 502:
                if postnum == 1:
                    # postlist.append({"repo_id":repo_name,"discussion_id":0,"status":"empty"})
                    try:
                        with open(dump_path, "a") as f:
                            writer = csv.DictWriter(f, fieldnames=headers)
                            writer.writerow(
                                {
                                    "repo_id": repo_name,
                                    "discussion_id": 0,
                                    "status": "empty",
                                }
                            )
                    except Exception as e:
                        print("error: ", e)

                break
            elif e.response.status_code == 410:
                # postlist.append({"repo_id":repo_name,"discussion_id":postnum,"status":"deleted"})
                try:
                    with open(dump_path, "a") as f:
                        writer = csv.DictWriter(f, fieldnames=headers)
                        writer.writerow(
                            {
                                "repo_id": repo_name,
                                "discussion_id": postnum,
                                "status": "deleted",
                            }
                        )
                except Exception as e:
                    print("error: ", e)

                postnum += 1
            elif e.response.status_code == 401:
                # postlist.append({"repo_id":repo_name,"discussion_id":-1, "status": "private repository"})
                try:
                    with open(dump_path, "a") as f:
                        writer = csv.DictWriter(f, fieldnames=headers)
                        edict = {
                            "repo_id": repo_name,
                            "discussion_id": -1,
                            "status": "private repository",
                        }
                        writer.writerow(edict)
                except Exception as e:
                    print("error: ", e)

                break
            elif e.response.status_code == 429:
                print(
                    f"ratelimited at model {repo_name}, sleeping full time window and retrying"
                )
                time.sleep(300)
            elif e.response.status_code == 403:
                # postlist.append({"repo_id":repo_name,"discussion_id":0,"status":"discussions disabled"})
                try:
                    with open(dump_path, "a") as f:
                        writer = csv.DictWriter(f, fieldnames=headers)
                        writer.writerow(
                            {
                                "repo_id": repo_name,
                                "discussion_id": 0,
                                "status": "discussions disabled",
                            }
                        )
                except Exception as e:
                    print("error: ", e)

                break
            elif e.response.status_code == 504:
                print("error 504, sleeping")
                time.sleep(60)

            else:
                print("unexpected error: ", e.response)
                print(e)
                break

        except HFValidationError as e:
            with open(weirder_path, "a") as f:
                edict = {"repo_id": repo_name, "error": str(e)}
                json.dump(edict, f)
            break
    return postlist


def file_setup(dump_path):

    resume_id = None
    if os.path.exists(dump_path) and os.path.getsize(dump_path) > 0:
        out = pd.read_csv(dump_path, on_bad_lines="skip")  # skips a truncated last line
        resume_id = out["repo_id"].iloc[-1]
        out[out["repo_id"] != resume_id].to_csv(dump_path, index=False)
        print(f"Resuming from repo_id {resume_id}")

    found = resume_id is None
    if not os.path.exists(dump_path) or os.path.getsize(dump_path) == 0:
        with open(dump_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
    return found, resume_id


def main():
    global ratelimitcounter
    ratelimitcounter = args.ratelimit
    # current_time = int(datetime.now().timestamp())

    filename, _filetype = os.path.splitext(args.file)
    global dump_path
    global weird_path
    global weirder_path

    # TODO: replace this method with dynamically naming. find the most recent/largest file,
    i = [int(s) for s in re.findall(r"\d+", filename)]

    dump_path = os.path.abspath(
        os.path.join(
            os.getcwd(),
            "hf_files",
            "community",
            f"community_posts_{i}.csv",
        )
    )

    weird_path = os.path.abspath(
        os.path.join(
            os.getcwd(),
            "hf_files",
            "community",
            f"community_posts_{i}_weird.json",
        )
    )
    weirder_path = os.path.abspath(
        os.path.join(
            os.getcwd(),
            "hf_files",
            "community",
            f"community_posts_{i}_hf-valid-error.json",
        )
    )
    # headers=repo_discussions[0].keys()
    model_path = os.path.abspath(os.path.join(os.getcwd(), args.file))
    found, resume_id = file_setup(dump_path)
    for chunk in tqdm(pd.read_csv(model_path, chunksize=50)):
        if not found:
            hit = chunk["id"] == resume_id
            if not hit.any():
                continue  # whole chunk already done
            chunk = chunk.loc[hit.idxmax() :]  # start at the resume repo_id
            found = True
        for model in chunk["id"]:
            get_repo_posts(model.strip(), dump_path, weird_path)
            # all_discussions.extend(discussions)
    print("finished run and saved to ", dump_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    # TODO: more/better args
    parser.add_argument("-f", "--file", type=str, help="name of model file in hf_files")
    parser.add_argument(
        "-r",
        "--ratelimit",
        type=int,
        default=500,
        help="huggingface api rate limit per 5 minutes, defaults to 500",
    )
    args = parser.parse_args()
    main()
