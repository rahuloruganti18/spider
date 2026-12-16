import scrapy
import json
from collections import deque
from ...items import ProductItem
import chompjs

import sys
import pyodbc
import re

from ...database import site_config
from ...database.db import get_connection
from ...database.site_config import get_site_config
from ...database.site_config import get_conversion_rate


class OzonkzProductsSpider(scrapy.Spider):
    name = "ozonkz_products"
    # allowed_domains = ["ozon.kz"]
    start_urls = ["https://ozon.kz/category/shampuni-i-konditsionery-35438/"]

    custom_settings = {
        "DOWNLOAD_DELAY": 0.1,
        "CONCURRENT_REQUESTS": 1,
        "COOKIES_ENABLED": True,
        # "USER_AGENT": headers["user-agent"],
        "FEED_EXPORT_ENCODING": "utf-8",
        "ZYTE_API_KEY": "4aedf7271b094e2eba18ba9c2ab87eda",
        "DOWNLOADER_MIDDLEWARES": {
            "model.middlewares.ModelDownloaderMiddleware": 543,
        },
    }
    # custom_settings = {"ROBOTSTXT_OBEY": False, "LOG_LEVEL": "DEBUG"}

    headers = {
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "accept-language": "en-US,en;q=0.9",
        "cookie": "__Secure-ETC=2ebe847b712a7aaab09d249123748de0; __Secure-access-token=12.0.5W7LXSFCQgalD4H14xPp_w.23.ARhmgFvyuOBxNzH0a0moDakZrl4HgT-Biwzpua1YL_K2Txm12SWpw8SMeCIFX7AwX23sqs06x4_5u34lGdC6N9YyeSLce-5sYjpsni3sEQYlm4ud2knIeAUeenvdfCASaQ..20261118072857.0.K4cVxhHiulJTpvetn9IabtYAmzACvDUpwX-YcPzO9Ng.1499954acaa3111ee; __Secure-refresh-token=12.0.5W7LXSFCQgalD4H14xPp_w.23.ARhmgFvyuOBxNzH0a0moDakZrl4HgT-Biwzpua1YL_K2Txm12SWpw8SMeCIFX7AwX23sqs06x4_5u34lGdC6N9YyeSLce-5sYjpsni3sEQYlm4ud2knIeAUeenvdfCASaQ..20261118072857.0.PvqdUjTpMSFA0Eml-Dpe-yjk52X_7BLSuLJhHOqtzEc.142820d70281f16c; __Secure-ab-group=23; __Secure-user-id=0; xcid=e9a3f0865557bd2079acb728cb00e43f; __Secure-ext_xcid=e9a3f0865557bd2079acb728cb00e43f; x-o3-timezone=-330; abt_data=7.f1eRzdVmivPa9QviMCuGAvRVN93YLo1tAfBCqX1gTjQ2K5NCHnp3oDPc0iCz-czYbDDTS1knKOCmcafE6ZQAI0K4Y3pb5fzwGHeFzSECmzUT67a-9CWycDdy64-qPzKuyWVMrt7SV9mM-5NxloRYZAAOtWL6Pd6H1Nl6_UcoDpfmzA880G3XKD4Qj5vCbAS3NYgVdl8JM1e-FvCSCNZv-tIgKn1ChSBhsPdjEKmjREUoI3mWL-Jfy9d0viihfLFa2JSIy6gFu1i33fRDmot98lKs6QG5KhFJ-9378PRwv-A9D7XkFuA1F19bNIjnOjCXz6YWbiHfnIYncaZXe0r8_vIDYEnzlbDPSVKH3OxFyHefE-7qUU2I5xlyGEj6BcbKIOoRYtomiSY6XbYOkhmfd6BA4mLEh7I89evTTtj5jfiYd1tLerpHujOGH6_Bh95QEPDlFa4bm5Wcj9823QXnRZE8BlnuK09mPBPh3X9Ws1kl251wqJo3kn2uYE4sYTNDZWjndrbfoz1Uh3Uz8jcrKpEfFOJkW-fQNlIUnKrjACEg1w8jnfuRLFt1BaCxkvCgpE4KWSvLOlkEfRbDiEmeAhXwQq9nJi--kZk001CXiuE",
        "priority": "u=0, i",
        "sec-ch-ua": '"Not-A.Brand";v="99", "Google Chrome";v="157", "Chromium";v="157"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36",
    }

    domain = "https://ozon.kz"
    MAX_PAGES = 100  # max listing pages to scrape per category

    # ------------------------------------------------------------------
    # Build the queue of categories that still need to be scraped
    # ------------------------------------------------------------------
    def build_category_queue(self):
        connection = get_connection()
        cursor = connection.cursor()

        site_id = 1190
        site = get_site_config(site_id)
        site_code = site["site_code"]
        category_table = site["category_table"]
        product_table = site["product_table"]
        archive_table = site["archive_table"]
        print(category_table)
        print(archive_table)

        max_vsel = f"SELECT TOP 1 RecordDate, Version FROM {archive_table} WITH (NOLOCK) ORDER BY RecordDate DESC"

        try:
            cursor.execute(max_vsel)
            max_vrow = cursor.fetchone()
            currentversion = (max_vrow.Version + 1) if max_vrow else 1
            print(f"Current Version: {currentversion}")

        except (pyodbc.ProgrammingError, Exception) as e:
            # Check if the error is due to a missing table
            if "Invalid object name" in str(e):
                currentversion = 1
            else:
                print(f"An unexpected database error occurred: {e}")
                raise e

        usdequal = get_conversion_rate(site_code)

        # NOTE: "TOP 1" removed so ALL categories are loaded
        sql = f"""SELECT SubCategoryID, SubCategoryName, SubCategoryURL, CurrentVersion FROM {category_table} WITH (NOLOCK) WHERE SubCategoryID NOT IN (SELECT ParentCategoryID FROM {category_table} WHERE ParentCategoryID IS NOT NULL) AND PriceICCategoryID IS NOT NULL AND SubCategoryName NOT LIKE '%all%' ORDER BY SubCategoryID"""
        cursor.execute(sql)
        rows = cursor.fetchall()
        print("TOTAL CATEGORY URLS:", len(rows))

        queue = deque()
        for row in rows:
            cat_id = row[0]
            category_name = row[1]
            category_url = row[2]
            category_version = row[3]

            if not category_url:
                print(f"SKIPPING CATEGORY: {category_name} - URL is empty", flush=True)
                continue

            if category_version is not None and category_version >= currentversion:
                print(
                    f"ALREADY CATEGORY DOWNLOADED: "
                    f"{category_name} | "
                    f"DB VERSION: {category_version} | "
                    f"CURRENT VERSION: {currentversion}"
                )
                continue

            queue.append(
                {
                    "cat_id": cat_id,
                    "category_name": category_name,
                    "category_url": category_url,
                    "currentversion": currentversion,
                    "site_id": site_id,
                    "site_code": site_code,
                    "usdequal": usdequal,
                    "category_table": category_table,
                }
            )

        cursor.close()
        connection.close()
        return queue

    # ------------------------------------------------------------------
    # Pop the next category from the queue and build its request
    # ------------------------------------------------------------------
    def next_category_request(self, priority=0):
        if not self.category_queue:
            print("ALL CATEGORIES DONE")
            return None

        meta = self.category_queue.popleft()
        print(
            "REQUESTING CATEGORY:",
            meta["category_name"],
            "| remaining:",
            len(self.category_queue),
        )
        print("URL:", meta["category_url"])

        # reset per-category pagination state
        self.seen_products = set()  # product links already seen in this category
        self.seen_page_urls = (
            set()
        )  # listing page URLs already requested in this category

        return scrapy.Request(
            url=meta["category_url"],
            callback=self.parse,
            errback=self.category_failed,
            meta={**meta, "product_count": 0, "page_no": 1},
            dont_filter=True,
            priority=priority,
        )

    # ------------------------------------------------------------------
    # If a category / page request fails, move on to the next category
    # ------------------------------------------------------------------
    def category_failed(self, failure):
        print("CATEGORY REQUEST FAILED:", failure.request.url, failure.value)
        req = self.next_category_request(priority=-100)
        if req:
            yield req

    # ------------------------------------------------------------------
    # Only the FIRST category is requested here; the rest are chained
    # ------------------------------------------------------------------
    async def start(self):
        print("######## START REQUESTS ########")
        self.category_queue = self.build_category_queue()

        first = self.next_category_request()
        if first:
            yield first

    # ------------------------------------------------------------------
    # Category listing page: product links -> next page -> next category
    # ------------------------------------------------------------------
    def parse(self, response):
        print("\n======================================")
        print("CURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        print("======================================")

        meta = {
            "cat_id": response.meta["cat_id"],
            "category_name": response.meta["category_name"],
            "category_url": response.meta["category_url"],
            "currentversion": response.meta["currentversion"],
            "site_id": response.meta["site_id"],
            "site_code": response.meta["site_code"],
            "usdequal": response.meta["usdequal"],
            "category_table": response.meta["category_table"],
            "product_count": int(response.meta.get("product_count") or 0),
            "page_no": int(response.meta.get("page_no") or 1),
        }
        page_no = meta["page_no"]

        # ---- products on this page (only NEW ones count) ----
        new_on_page = 0
        for prd_data in response.xpath('.//div[starts-with(@class, "tile-root ")]'):
            href = prd_data.xpath(".//a/@href").get()
            if not href:
                continue

            # same product seen on an earlier page => skip
            key = href.split("?")[0]
            if key in self.seen_products:
                continue
            self.seen_products.add(key)
            new_on_page += 1

            # running total of unique products found for this category
            meta["product_count"] += 1

            product_url = self.domain + href
            print(product_url)

            yield scrapy.Request(
                url=product_url,
                callback=self.product_parse,
                meta=dict(meta),
                dont_filter=True,
            )

        print(
            f"PAGE {page_no}: {new_on_page} new products | total so far: {meta['product_count']}"
        )

        # ---- next page of the SAME category (carries the running count) ----
        next_page_div = response.xpath(
            './/div[starts-with(@id, "state-infiniteVirtualPaginator")]/@data-state'
        ).get()
        next_page_url = None
        stop_reason = None

        if next_page_div:
            try:
                next_raw = json.loads(next_page_div).get("nextPage") or ""
            except Exception as e:
                next_raw = ""
                print("paginator json parse failed:", e)

            if next_raw:
                # drop the paginator token part, and remove ONLY layout_page_index=2
                # (not =20..29 / =200..), which the old .replace() corrupted
                cleaned = next_raw.split("&paginator")[0]
                cleaned = re.sub(r"layout_page_index=2(?!\d)", "", cleaned)
                next_page_url = self.domain + cleaned

                # page number the site says comes next
                m = re.search(r"[?&]page=(\d+)", cleaned)
                next_no = int(m.group(1)) if m else page_no + 1

                if new_on_page == 0:
                    stop_reason = "page had no new products"
                elif next_no <= page_no:
                    stop_reason = (
                        f"next page number {next_no} is not after current {page_no}"
                    )
                elif next_page_url in self.seen_page_urls:
                    stop_reason = "next page URL already visited"

        if not stop_reason and page_no >= self.MAX_PAGES:
            stop_reason = f"reached page limit ({self.MAX_PAGES})"

        if next_page_url and not stop_reason:
            self.seen_page_urls.add(next_page_url)
            meta["page_no"] = next_no
            print("NEXT PAGE:", next_no, next_page_url)

            yield response.follow(
                url=next_page_url,
                callback=self.parse,
                errback=self.category_failed,
                meta=dict(meta),
                dont_filter=True,
            )
            return

        if stop_reason:
            print("STOPPING PAGINATION:", stop_reason)

        # ---- last page of this category: update DB, then start next category ----
        print("No more pages to scrape for:", meta["category_name"])
        print("FINAL PRODUCT COUNT:", meta["product_count"], flush=True)

        connection = get_connection()
        cursor = connection.cursor()

        sql = f"""
            UPDATE {meta["category_table"]}
            SET
                CurrentVersion = ?,
                ActualProductCount = ?
            WHERE SubCategoryURL = ?
        """
        values = (
            meta["currentversion"],
            meta["product_count"],
            meta["category_url"],
        )

        print("SQL QUERY:", sql, flush=True)
        print("VALUES:", values, flush=True)

        cursor.execute(sql, values)
        connection.commit()

        cursor.close()
        connection.close()

        # low priority => this category's pending product requests run first,
        # and only then does the next category begin
        req = self.next_category_request(priority=-100)
        if req:
            yield req

    # ------------------------------------------------------------------
    # Product page (unchanged)
    # ------------------------------------------------------------------
    def product_parse(self, response):
        print(response.url)
        print("\n======================================")
        print("CURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        print("======================================")

        cat_id = response.meta["cat_id"]
        category_name = response.meta["category_name"]
        category_url = response.meta["category_url"]
        currentversion = response.meta["currentversion"]
        site_id = response.meta["site_id"]
        site_code = response.meta["site_code"]
        usdequal = response.meta["usdequal"]
        category_table = response.meta["category_table"]
        print("########################################page")

        img_data = response.xpath(
            './/div[starts-with(@class, "pdp_au0 pdp_x0")]//img/@src'
        ).getall()
        image = "|".join(img_data)
        if image:
            image = image.replace("wc50", "wc1400")
        print(image)

        # ---------- JSON-LD ----------
        rating_data = response.xpath(
            './/script[@type="application/ld+json" and contains(text(), "description")]/text()'
        ).get()
        rt_json = json.loads(rating_data) if rating_data else {}

        agg = rt_json.get("aggregateRating") or {}
        rating = agg.get("ratingValue", "")
        print(rating)
        no_of_rating = agg.get("reviewCount", "")
        print(no_of_rating)
        brand = rt_json.get("brand", "")
        if isinstance(brand, dict):
            brand = brand.get("name", "")
        print(brand)
        description = rt_json.get("description", "")
        print(description)

        # ---------- collect products into one list ----------
        rows = []

        div_data = response.xpath(
            './/div[starts-with(@id,"state-webAspects-")]/@data-state'
        ).get()
        try:
            if not div_data:
                raise ValueError(
                    "no variants block on page (single product), using JSON-LD"
                )
            json_data = json.loads(div_data)
            for variants_data in json_data["aspects"]:
                for data in variants_data["variants"]:
                    try:
                        mrp_price = (
                            data["data"]["originalPrice"]
                            .replace("₸", "")
                            .replace(" ", "")
                            .replace("\u2009", "")
                            .replace("\xa0", "")
                            .strip()
                        )
                    except Exception:
                        mrp_price = ""

                    rows.append(
                        {
                            "product_id": data["sku"],
                            "product_url": self.domain + data["link"],
                            "is_available": (
                                1 if data["availability"] == "inStock" else 2
                            ),
                            "price": data["price"],
                            "mrp_price": mrp_price,
                            "img_url": data["data"]["coverImage"].replace(
                                "wc140", "wc1400"
                            ),
                            "title": data["data"]["title"],
                            "pricePerUnit": data.get("pricePerUnit", ""),
                        }
                    )
        except Exception as e:
            print("variant parse failed:", e)

        # fallback: no variants found, use JSON-LD
        if not rows:
            offers = rt_json.get("offers", {})
            stock = offers.get("availability", "").split("/")[-1]

            # JSON-LD "image" can be a LIST of urls -> DB needs a plain string
            ld_image = rt_json.get("image", "")
            if isinstance(ld_image, (list, tuple)):
                ld_images = [str(i) for i in ld_image if i]
            elif ld_image:
                ld_images = [str(ld_image)]
            else:
                ld_images = []

            main_img = ld_images[0] if ld_images else ""
            if main_img:
                main_img = main_img.replace("wc140", "wc1400")

            # if the page had no gallery images, use the JSON-LD ones
            if not image and ld_images:
                image = "|".join(ld_images)

            rows.append(
                {
                    "product_id": rt_json.get("sku", ""),
                    "product_url": offers.get("url", response.url),
                    "is_available": 1 if stock.lower() == "instock" else 2,
                    "price": offers.get("price", ""),
                    "mrp_price": "",
                    "img_url": main_img,
                    "title": rt_json.get("name", ""),
                    "pricePerUnit": "",
                }
            )

        # ---------- one item per product/variant ----------
        for r in rows:
            print(
                r["product_id"],
                r["product_url"],
                r["price"],
                r["mrp_price"],
                r["img_url"],
                r["title"],
                r["pricePerUnit"],
            )
            print("===========================================")

            ProductCodeName = "SKU"
            ProductCodevalue = r["product_id"]

            item = ProductItem()

            item["title"] = r["title"]
            item["price"] = r["price"]
            item["was_price"] = r["mrp_price"]
            item["link"] = r["product_url"]
            item["image"] = r["img_url"]
            item["sku"] = r["product_id"]
            item["ProductCodeName"] = ProductCodeName
            item["ProductCodevalue"] = ProductCodevalue
            item["is_available"] = r["is_available"]
            item["brand"] = brand
            item["rating"] = rating
            item["product_rating"] = rating
            item["product_total_ratings"] = no_of_rating
            item["description"] = description
            item["ingredients"] = ""
            item["multiimages"] = image
            item["qty"] = ""
            item["cat_id"] = cat_id
            item["category_name"] = category_name
            item["category_url"] = category_url
            item["currentversion"] = currentversion
            item["site_id"] = site_id
            item["site_code"] = site_code
            item["usdequal"] = usdequal
            item["category_table"] = category_table
            item["unitprice"] = r["pricePerUnit"]

            yield item
