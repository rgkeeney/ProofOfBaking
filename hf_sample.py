import argparse
import csv
import os
import time
import traceback

from datetime import datetime
from huggingface_hub import HfApi
from huggingface_hub.utils import HfHubHTTPError, logging


def get_models_since(start: int, filters, cardData: bool):
    # first model upload timestamp: 1646263744
    # for recordkeeping and minimizing redundant future scrapes
    # future me here, I need to do a full rescrape to see what got deleted anyways
    logging.set_verbosity_error()
    current_time = int(datetime.now().timestamp())
    if args.filters:
        dump_path = os.path.abspath(
            os.path.join(
                os.getcwd(),
                args.directory,
                f"{'-'.join(args.filters)}-model_metadata_{current_time}.csv",
            )
        )
    else:
        dump_path = os.path.abspath(
            os.path.join(
                os.getcwd(), args.directory, f"model_metadata_{current_time}.csv"
            )
        )

    models = iter(
        api.list_models(
            filter=filters,
            sort="created_at",
            full=True,
            cardData=args.cardData,
            fetch_config=False,
        )
    )
    first_model = True
    model_data = []
    counter = 0
    total_written = 0
    for modelret in models:
        try:
            model = modelret.__dict__
            if int(model["created_at"].timestamp()) < start:
                break
            model.pop("siblings")
            model.pop("eval_results",None)
            model_data.append(model)
            if first_model:
                with open(dump_path, "w", newline="", encoding="utf-8") as f:
                    headers = model.keys()
                    writer = csv.DictWriter(f, fieldnames=headers)
                    writer.writeheader()
                first_model = False
                print("sucessfully wrote headers")
            counter += 1
            if counter > (args.ratelimit * 95):
                total_written += counter
                print(
                    f"hit internal rate, writing models and waiting, {total_written} in total written"
                )

                with open(dump_path, "a", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=model_data[0].keys())
                    writer.writerows(model_data)
                    model_data = []
                time.sleep(60)
                counter = 0

        except HfHubHTTPError as e:
            print(e)
            print(f"hit huggingface error, writing  {len(model_data)} models and waiting")
            with open(dump_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=model_data[0].keys())
                writer.writerows(model_data)
                model_data = []
                time.sleep(180)
        except StopIteration:
            print("hit end of generator, writing remaining models")
            with open(dump_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=model_data[0].keys())
                writer.writerows(model_data)
            break
        except Exception as e:
            print(f"-------- Error ---------------\n")
            traceback.print_exc()
    with open(dump_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=model_data[0].keys())
        writer.writerows(model_data)
    print("scrape successful")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    api = HfApi()
    parser.add_argument(
        "-t",
        "--timestamp",
        default=1646263744,
        help="Unix timestamp that the scraper will stop at. Defaults to first timestamp created at 1646263744",
    ) 
    parser.add_argument(
        "-f",
        "--filters",
        type=str,
        nargs="*",
        default=None,
        help="tags to filter the model by",
    )
    parser.add_argument(
        "--cardData",
        action="store_true",
        help="If model card data should be included in return value, defaults to false unless added as a flag",
    )
    parser.add_argument(
        "-d",
        "--directory",
        default="hf_files/model_metadata",
        help="directory to send output to",
    )
    parser.add_argument(
        "-r",
        "--ratelimit",
        type=int,
        default=500,
        help="huggingface api rate limit per 5 minutes, defaults to 500",
    )
    args = parser.parse_args()
    get_models_since(int(args.timestamp), args.filters, args.cardData)
