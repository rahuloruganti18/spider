import scrapy
from ...items import ProductItem, CategoryDetailsItem
import pyodbc
import json
import datetime
import os
import re
import html

from ...database.db import get_connection
from ...database.site_config import get_site_config
from ...database.site_config import get_conversion_rate


class ExampleSpider(scrapy.Spider):

    print("######## EXAMPLE MAKEUPUA FILE LOADED ########")

    name = "mercaes_prod"
    # allowed_domains = ["https://makeup.ua/ua/"]
    # start_urls = ["https://makeup.ua/ua/"]

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.site_id = 458
        site = get_site_config(self.site_id)

        self.site_code = site["site_code"]
        self.category_table = site["category_table"]
        self.products_table = site["products_table"]
        self.archive_table = site["archive_table"]

        print("SITE CODE:", self.site_code, flush=True)
        now = datetime.datetime.now()
        log_date = now.strftime("%Y-%m-%d")

        if self.site_code:

            log_dir = rf"C:\Logs\{self.site_code}"

            os.makedirs(log_dir, exist_ok=True)

            self.log_file_path = os.path.join(
                log_dir, f"product_update_errors_{log_date}.log"
            )

            # print("SITE CODE:", self.site_code, flush=True)
            print("LOG FILE:", self.log_file_path, flush=True)

        else:
            now = datetime.datetime.now()
            log_date = now.strftime("%Y-%m-%d")
            log_dir = r"C:\Logs\{site_code}"
            os.makedirs(log_dir, exist_ok=True)

            self.log_file_path = os.path.join(
                log_dir, f"product_update_errors_{log_date}.log"
            )

    async def start(self):
        print("######## START REQUESTS ########", flush=True)

        connection = get_connection()
        cursor = connection.cursor()

        site_id = self.site_id
        site_code = self.site_code
        category_table = self.category_table
        products_table = self.products_table
        archive_table = self.archive_table
        print(category_table)
        print(products_table)
        print(archive_table)
        # exit()
        max_vsel = f"SELECT TOP 1 RecordDate, Version FROM {archive_table} WITH (NOLOCK) ORDER BY RecordDate DESC"

        try:
            cursor.execute(max_vsel)
            max_vrow = cursor.fetchone()
            currentversion = (max_vrow.Version + 1) if max_vrow else 1
            print(f"Current Version: {currentversion}")

        except (pyodbc.ProgrammingError, Exception) as e:
            # Check if the error is due to a missing table
            if "Invalid object name" in str(e):
                # print("Table does not exist. Defaulting version to 1.")
                currentversion = 1
            else:
                print(f"An unexpected database error occurred: {e}")
                raise e

        usdequal = get_conversion_rate(site_code)
        sql = f"SELECT SubCategoryID,SubCategoryName,SubCategoryURL,CurrentVersion FROM {category_table} WITH (NOLOCK) WHERE SubCategoryID NOT IN (SELECT ParentCategoryID FROM {category_table} WHERE ParentCategoryID IS NOT NULL) AND PriceICCategoryID IS NOT NULL AND SubCategoryName NOT LIKE '%all%' ORDER BY SubCategoryID"

        cursor.execute(sql)
        rows = cursor.fetchall()
        print("TOTAL CATEGORY URLS:", len(rows))
        # exit()
        self.site_code = site_code
        self.currentversion = currentversion
        for row in rows:

            cat_id = row[0]
            category_name = row[1]
            category_url = row[2]
            self.category_url = category_url
            category_version = row[3]

            print("REQUESTING CATEGORY:", category_name)
            print("URL:", category_url)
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

            split = category_url.split("/")
            cit = split[-1]

            category_url1 = (
                f"https://tienda.mercadona.es/api/categories/{cit}/?lang=en&wh=bcn1"
            )

            yield scrapy.Request(
                url=category_url1,
                # headers=self.headers,
                callback=self.parse,
                meta={
                    "cat_id": cat_id,
                    "category_name": category_name,
                    "category_url": category_url,
                    "currentversion": currentversion,
                    "site_id": site_id,
                    "site_code": site_code,
                    "usdequal": usdequal,
                    "category_table": category_table,
                    "handle_httpstatus_all": True,
                    "product_count": 0,
                },
                dont_filter=True,
            )
        # exit()
        cursor.close()
        connection.close()

    def parse(self, response):

        print("\n======================================")
        print("Parse CURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        # print("STATUS:", response.text)
        print("======================================")

        cat_id = response.meta["cat_id"]
        category_name = response.meta["category_name"]
        category_url = response.meta["category_url"]
        currentversion = response.meta["currentversion"]
        site_id = response.meta["site_id"]
        site_code = response.meta["site_code"]
        usdequal = response.meta["usdequal"]
        category_table = response.meta["category_table"]
        product_count = ""
        print("########################################parse_page")
        connection = get_connection()
        cursor = connection.cursor()
        products_table = self.products_table

        json_data = json.loads(response.text)
        # print(json_data)
        # exit()
        # product_count = json_data["totalCount"]
        # product_elements = json_data["products"]

        for category in json_data.get("categories", []):
            for product in category.get("products", []):

                price = product.get("price_instructions", {}).get("unit_price")
                product_url = product.get("share_url", "")

                title = html.unescape(product.get("display_name", ""))
                title = title.strip().replace("'", "''")

                product_url = product_url.replace("'", "''")

                product_id = product.get("id")

                unitprice = product.get("price_instructions", {}).get("size_format")
                qty = product.get("price_instructions", {}).get("unit_size")

                description = title + " - " + str(product_id)

                image = product.get("thumbnail")

                was_price = product.get("price_instructions", {}).get(
                    "previous_unit_price"
                )
                if was_price is not None:
                    was_price = str(was_price).strip()

                ProductCodevalue = product_id

                ProductCodeName = "Id"
                # ProductCodevalue = product_id
                # ProductCodevalue = str(product_id).strip() if product_id is not None else ""

                print("TITLE:", title)
                print("PRICE:", price)
                print("URL:", product_url)
                print("IMAGE:", image)
                print("was_price:", was_price)
                print("SKU:", product_id)
                print("ProductCodeName:", ProductCodeName)
                print("ProductCodevalue:", ProductCodevalue)
                # print("BRAND:", brand)
                # print("RATING:", rating)
                # print("TOTAL RATINGS:", noof_rating)
                print("DESCRIPTION:", description)
                # print("IS_AVAILABLE:", is_available)
                print("unitprice:", unitprice)
                print("qty", qty)
                # print("MULTI IMAGES:", multiimages)
                print("-" * 80)
                # exit()

                item = ProductItem()

                item["title"] = title
                item["price"] = price
                item["link"] = product_url
                item["image"] = image
                item["was_price"] = was_price
                item["sku"] = product_id
                item["ProductCodeName"] = ProductCodeName
                item["ProductCodevalue"] = ProductCodevalue
                # item["brand"] = brand
                # item["rating"] = rating
                # item["product_rating"] = rating
                # item["product_total_ratings"] = noof_rating
                item["description"] = description
                item["cat_id"] = cat_id
                item["category_name"] = category_name
                item["category_url"] = category_url
                item["currentversion"] = currentversion
                item["site_id"] = site_id
                item["site_code"] = site_code
                item["usdequal"] = usdequal
                item["category_table"] = category_table
                item["qty"] = qty
                # item["is_available"] = is_available
                # item["multiimages"] = multiimages

                yield item

        print("NO MORE PAGES", flush=True)
        print("CRAWLING FINISHED", flush=True)
        # exit()

        # --------------------------------------------------
        # GET CATEGORY DATA
        # --------------------------------------------------

        cat_id = response.meta["cat_id"]
        category_url = category_url
        category_table = response.meta["category_table"]
        currentversion = response.meta["currentversion"]
        product_count = response.meta["product_count"]
        site_code = response.meta["site_code"]

        # --------------------------------------------------
        # SEND CATEGORY DATA TO PIPELINE
        # --------------------------------------------------

        item = CategoryDetailsItem()

        item["cat_id"] = cat_id
        item["category_url"] = category_url
        item["category_table"] = category_table
        item["currentversion"] = currentversion
        item["product_count"] = product_count
        item["site_code"] = site_code

        print("######## CATEGORY UPDATE ITEM ########", flush=True)
        print("CAT ID:", cat_id, flush=True)
        print("CATEGORY URL:", category_url, flush=True)
        print("CATEGORY TABLE:", category_table, flush=True)
        print("CURRENT VERSION:", currentversion, flush=True)
        print("PRODUCT COUNT:", product_count, flush=True)

        yield item
