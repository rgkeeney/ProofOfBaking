import argparse
import csv
import json
import os
import re
import pandas as pd
import time
from datetime import datetime

from dotenv import load_dotenv
from huggingface_hub import DiscussionComment, HfApi
from huggingface_hub.utils import HfHubHTTPError
from tqdm import tqdm

load_dotenv()
api = HfApi(token=os.getenv("HF_TOKEN"))

#ratelimitcounter=int

def get_repo_posts(repo_name, dump_path, weird_path):

    #
    # global ratelimitcounter
    if ratelimitcounter <= 5:
        time.sleep(300)
        ratelimitcounter = args.ratelimit
    postnum = 1
    postlist = []
    while True:
        try:
            fulldiscussion = api.get_discussion_details(
                repo_id=repo_name,
                repo_type="model",
                discussion_num=postnum,
                token=os.getenv("HF_TOKEN"),
            )
            ratelimitcounter -= 1
            #info shared between comments in the same thread
            infodict = {
                "repo_id": fulldiscussion.repo_id,
                "title": fulldiscussion.title,
                "status": fulldiscussion.status,
                "discussion_id": postnum,
                "is_pull_request": fulldiscussion.is_pull_request,
                "original_author": fulldiscussion.author,
                "url": fulldiscussion.url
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
                    if len(set(commentdict.keys()).difference(headers)) > 0:
                        with open(weird_path, "a") as f:
                            try:
                                print("weirdness at model ", repo_name)
                                print(set(commentdict.keys()) - set(headers))
                                commentdict["created_at"] = str(
                                    commentdict["created_at"]
                                )
                                json.dump(commentdict, f)
                            except Exception as e:
                                print(f"error {e} at model {repo_name}")
                            finally:
                                print("something went terribly wrong")
                                break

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
                time.sleep(60)

            else:
                print("unexpected error: ", e.response)
                print(e)
                break
    return postlist


def main():
    global ratelimitcounter
    ratelimitcounter = args.ratelimit
    current_time = int(datetime.now().timestamp())

    filename, _filetype = os.path.splitext(args.file)
    global dump_path
    global weird_path
    #TODO: replace this method with dynamically naming. find the most recent/largest file, 
    i, j = [int(s) for s in re.findall(r"\d+", filename)]
    terms = pd.read_csv(args.file)["id"].tolist()
    
    dump_path = os.path.abspath(
        os.path.join(
            os.getcwd(),
            "hf_files",
            "community",
            f"community_posts_{i}-{j}_{current_time}.csv",
        )
    )
    weird_path = os.path.abspath(
        os.path.join(
            os.getcwd(),
            "hf_files",
            "community",
            f"community_posts_{i}-{j}_weird.json",
        )
    )
    #I'd prefer not to do this but I don't want to rewrite to be able to have the correct headers on a file even if the first entry is empty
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
        "og_author",
        "url",
    ]

    # headers=repo_discussions[0].keys()
    model_path = os.path.abspath(os.path.join(os.getcwd(), args.file))
    with open(model_path, "r") as f:
        model_names = f.readlines()
    with open(dump_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()

    for model in tqdm(model_names, leave=False):
        get_repo_posts(model.strip(), dump_path, weird_path)
        # all_discussions.extend(discussions)
    print("finished run and saved to ", dump_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    #TODO: more/better args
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
