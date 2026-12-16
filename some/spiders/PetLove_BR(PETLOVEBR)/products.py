import scrapy
import json
from ...items import ProductItem
import chompjs

import sys
import pyodbc
import re

from ...database import site_config
from ...database.db import get_connection
from ...database.site_config import get_site_config
from ...database.site_config import get_conversion_rate


class PetloveProductsSpider(scrapy.Spider):
    name = "petlove_products"
    allowed_domains = ["www.petlove.com.br"]
    start_urls = ["https://www.petlove.com.br/cachorro/racoes/racao-natural?page=1"]

    custom_settings = {
        "DOWNLOAD_DELAY": 3,
        "CONCURRENT_REQUESTS": 1,
        "COOKIES_ENABLED": True,
        # "USER_AGENT": headers["user-agent"],
        "FEED_EXPORT_ENCODING": "utf-8",
        "ZYTE_API_KEY": "a50e118938824ee7bc1fa1fd743357c0",
        "DOWNLOADER_MIDDLEWARES": {
            "model.middlewares.ModelDownloaderMiddleware": 543,
        },
    }

    domain = "https://www.petlove.com.br"

    async def start(self):

        print("######## START REQUESTS ########")

        connection = get_connection()
        cursor = connection.cursor()
        """site_config.load_site_config()

        print(site_config.SITE_ID)
        print(site_config.SITE_CODE)
        print(site_config.CATEGORY_TABLE)
        print(site_config.PRODUCT_TABLE)
        print(site_config.ARCHIVE_TABLE)
        site_id = site_config.SITE_ID
        site_code = site_config.SITE_CODE
        category_table = site_config.CATEGORY_TABLE
        archive_table = site_config.ARCHIVE_TABLE"""
        site_id = 1153
        site = get_site_config(site_id)
        site_code = site["site_code"]
        category_table = site["category_table"]
        products_table = site["products_table"]
        archive_table = site["archive_table"]
        # archive_table = f"{site_code}_Products_Archive"
        print(category_table)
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

        # category_table = f"{site_code}_Categories"

        usdequal = get_conversion_rate(site_code)
        # print(usdequal)
        # exit()
        sql = f"SELECT  SubCategoryID,SubCategoryName,SubCategoryURL,CurrentVersion FROM {category_table} WITH (NOLOCK) WHERE SubCategoryID NOT IN (SELECT ParentCategoryID FROM {category_table} WHERE ParentCategoryID IS NOT NULL) AND PriceICCategoryID IS NOT NULL AND SubCategoryName NOT LIKE '%all%' ORDER BY SubCategoryID"

        cursor.execute(sql)
        rows = cursor.fetchall()
        print("TOTAL CATEGORY URLS:", len(rows))
        # exit()

        for row in rows:

            cat_id = row[0]
            category_name = row[1]
            category_url = row[2]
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

            yield scrapy.Request(
                url=category_url,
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
                },
                dont_filter=True,
            )
        # exit()

        cursor.close()
        connection.close()

    def parse(self, response):
        print(response.url)

        print("\n======================================")
        print("CURRENT PAGE:", response.url)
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
        print("########################################page")

        product_count = ""

        div_data = response.xpath('.//div[@class="list"]//div[@class="list__item"]')
        for url_data in div_data:
            product_url = self.domain + url_data.xpath(".//a/@href").get()
            print(product_url)

            yield scrapy.Request(
                url=product_url,
                callback=self.product_parse,
                meta={
                    "cat_id": cat_id,
                    "category_name": category_name,
                    "category_url": category_url,
                    "currentversion": currentversion,
                    "site_id": site_id,
                    "site_code": site_code,
                    "usdequal": usdequal,
                    "category_table": category_table,
                    "product_count": product_count,
                },
                dont_filter=True,
            )

        next_page = response.xpath('.//a[@class="link mx-3 row-reverse"]/@href').get()
        print(next_page)
        print("--------------------------------------------------------------")
        if next_page:
            try:
                url1 = response.url.split("?")[0]
                next_page_url = url1 + str(next_page)
            except:
                next_page_url = response.url + str(next_page)
            print(next_page_url)

            yield response.follow(
                url=next_page_url,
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
                    "product_count": product_count,
                },
            )
        else:
            print("No more pages to scrape")

            cat_id = response.meta["cat_id"]
            category_url = response.meta["category_url"]
            category_table = response.meta["category_table"]

            # --------------------------------------------------
            # FINAL PRODUCT COUNT
            # --------------------------------------------------

            print("FINAL PRODUCT COUNT:", product_count, flush=True)

            # --------------------------------------------------
            # DATABASE CONNECTION
            # --------------------------------------------------

            connection = get_connection()
            cursor = connection.cursor()

            # --------------------------------------------------
            # UPDATE CATEGORY
            # --------------------------------------------------

            sql = f"""
                UPDATE {category_table}
                SET
                    CurrentVersion = ?,
                    ActualProductCount = ?
                WHERE SubCategoryURL = ?
            """

            values = (
                currentversion,
                product_count,
                category_url,
            )

            print("SQL QUERY:", sql, flush=True)
            print("VALUES:", values, flush=True)

            # --------------------------------------------------
            # EXECUTE UPDATE
            # --------------------------------------------------

            cursor.execute(sql, values)
            connection.commit()

            # --------------------------------------------------
            # CLOSE DATABASE
            # --------------------------------------------------

            cursor.close()
            connection.close()

    def product_parse(self, response):

        print("CURRENT PAGE:", response.url)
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
        print("########################################page")

        script_data = response.xpath(
            '//script[@data-hid="pdp-product-schema"]/text()'
        ).get()
        if not script_data:
            print("No product schema:", response.url)
            return
        try:
            json_data = json.loads(script_data)
        except json.JSONDecodeError:
            print("Bad product JSON:", response.url)
            return

        if isinstance(json_data, list):
            json_data = next((d for d in json_data if d.get("@type") == "Product"), {})

        img_list = "|".join(
            response.xpath('//div[@class="list__desktop"]/button//img/@src').getall()
        )

        agg = json_data.get("aggregateRating") or {}
        rating = agg.get("ratingValue")
        no_of_rating = agg.get("reviewCount")

        brand = json_data.get("brand")
        brand = brand.get("name") if isinstance(brand, dict) else brand

        variants = []
        if json_data.get("hasVariant"):
            for v in json_data["hasVariant"]:
                offer = v.get("offers") or {}
                variants.append(
                    {
                        "title": v.get("name"),
                        "img": v.get("image"),
                        "description": v.get("description"),
                        "sku": v.get("sku"),
                        "size": v.get("size"),
                        "price": offer.get("price"),
                        "availability": offer.get("availability"),
                        "url": offer.get("url"),
                    }
                )
        else:
            offers = json_data.get("offers") or {}
            inner = (offers.get("offers") or [{}])[0]
            inner_offer = inner.get("offers") or inner
            variants.append(
                {
                    "title": json_data.get("name"),
                    "img": json_data.get("image"),
                    "description": json_data.get("description"),
                    "sku": json_data.get("sku"),
                    "size": inner.get("size"),
                    "price": offers.get("lowPrice")
                    or offers.get("price")
                    or inner_offer.get("price"),
                    "availability": inner_offer.get("availability"),
                    "url": inner_offer.get("url"),
                }
            )

        items = []  # collect everything here, yield later
        for v in variants:
            is_available = (
                1 if (v["availability"] or "").split("/")[-1] == "InStock" else 2
            )
            product_url = response.urljoin(v["url"]) if v["url"] else response.url

            item = {
                "title": v["title"],
                "price": v["price"],
                "link": product_url,
                "img": v["img"],
                "multiimage_url": img_list,
                "sku": v["sku"],
                "description": v["description"],
                "brand": brand,
                "variant": v["size"],
                "rating": rating,
                "product_total_ratings": no_of_rating,
                "is_available": is_available,
            }
            items.append(item)

            print(product_url)
            print(v["title"])
            print(v["description"])
            print(v["img"])
            print(rating)
            print(no_of_rating)
            print(img_list)
            print(is_available)
            print(v["price"])
            print(v["sku"])
            print(brand)
            print(v["size"].replace(",", "."))
            print("-------------------------------------------------------------------")

            ProductCodeName = "SKU"
            ProductCodevalue = v["sku"]

            item = ProductItem()

            item["title"] = v["title"]
            item["price"] = v["price"]
            # item["was_price"] = mrp_price
            item["link"] = product_url
            item["image"] = v["img"]
            item["sku"] = v["sku"]
            item["ProductCodeName"] = ProductCodeName
            item["ProductCodevalue"] = ProductCodevalue
            item["is_available"] = is_available
            item["brand"] = brand
            item["rating"] = rating
            item["product_rating"] = rating
            item["product_total_ratings"] = no_of_rating
            item["description"] = v["description"]
            item["ingredients"] = ""
            item["multiimages"] = img_list
            item["qty"] = v["size"].replace(",", ".")
            item["cat_id"] = response.meta["cat_id"]
            item["category_name"] = response.meta["category_name"]
            item["category_url"] = response.meta["category_url"]
            item["currentversion"] = response.meta["currentversion"]
            item["site_id"] = response.meta["site_id"]
            item["site_code"] = response.meta["site_code"]
            item["usdequal"] = response.meta["usdequal"]
            item["category_table"] = response.meta["category_table"]
            # item['unitprice']= unitprice

            yield item
