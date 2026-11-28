import scrapy
from ...items import ProductItem, CategoryDetailsItem
import pyodbc
import json
import datetime
import os
import re

from ...database.db import get_connection
from ...database.site_config import get_site_config
from ...database.site_config import get_conversion_rate


class ExampleSpider(scrapy.Spider):

    print("######## EXAMPLE REAL COSMETICS FILE LOADED ########")

    name = "gslanka_prod"
    # allowed_domains = ["https://alexandar-cosmetics.ba/"]
    # start_urls = ["https://alexandar-cosmetics.ba/"]

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.site_id = 719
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

        try:
            product_elements = response.xpath(
                '//ul[contains(@class, "productgrid--items")]/li[contains(@class, "productgrid--item")]'
            )

            print("TOTAL PRODUCT ELEMENTS:", len(product_elements), flush=True)
            # exit()

            product_urls = []

            for product in product_elements:
                url = product.xpath(".//a/@href").get()
                # if url:
                #     product_urls.append(response.urljoin(url))

                if not url:
                    continue

                url = response.urljoin(url)
                print("PRODUCT URL:", url)
                product_urls.append(url)
                # exit()

                # cursor.execute(
                #     f"""SELECT productid, description, Version, SKU FROM {products_table} WHERE ProductURL = ?""",
                #     (url,),
                # )

                # product_record = cursor.fetchone()
                # if product_record and product_record[2] == currentversion:
                #     now = datetime.datetime.now()
                #     error_time = now.strftime("%Y-%m-%d %H:%M:%S")
                #     error_message = (
                #         f"[{error_time}] "
                #         f"PRODUCT RECORD IS SAME VERSION - ProductId : {product_record[0]} - ProductVersion : {product_record[2]}"
                #     )
                #     with open(self.log_file_path, "a", encoding="utf-8") as log_file:

                #         log_file.write(error_message + "\n")
                #     continue

                # if (
                #     product_record
                #     and product_record[0]
                #     and product_record[1]
                #     and product_record[1].strip()
                # ):
                #     # Existing product with a non-empty description.
                #     # Pass the existing listing-page product element.
                #     print("Calling existing product function")

                #     now = datetime.datetime.now()
                #     error_time = now.strftime("%Y-%m-%d %H:%M:%S")
                #     error_message = (
                #         f"[{error_time}] "
                #         f"Calling existing product function - ProductID : {product_record[0]} - ProductVersion : {product_record[2]}"
                #     )
                #     with open(self.log_file_path, "a", encoding="utf-8") as log_file:

                #         log_file.write(error_message + "\n")
                #     # exit()
                #     yield from self.existing_product(
                #         response=response,
                #         product=product,
                #         productid=product_record[0],
                #         url=url,
                #         sku=product_record[3],
                #     )
                # else:
                #     # Missing product or empty description
                #     product_urls.append(url)
        finally:
            cursor.close()
            connection.close()

        # print("PRODUCT URLS:", product_urls, flush=True)
        print("PRODUCTS URLS:", len(product_urls), flush=True)
        # exit()

        # ============================================================
        # CREATE REQUESTS
        # ============================================================

        for url in product_urls:

            if url.startswith("/"):
                url = response.urljoin(url)

            yield scrapy.Request(
                url=url,
                # headers=self.headers,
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
                    "handle_httpstatus_all": True,
                    "product_count": product_count,
                },
                dont_filter=True,
            )

        # product_count = response.xpath(
        #     '//form[@id="BrandListform"]//input[@id="count"]/@value'
        # ).get()

        product_count = int(product_count) if product_count else 0

        print("TOTAL PRODUCTS:", product_count, flush=True)

        next_page = response.xpath('//link[@rel="next"]/@href').get()

        # print("NEXT PAGE:", next_page, flush=True)
        # exit()

        if next_page:
            next_page = response.urljoin(next_page)

            print("NEXT PAGE:", next_page, flush=True)
            print("REQUESTING:", next_page, flush=True)
            # exit()

            # --------------------------------------------------
            # REQUEST NEXT PAGE
            # --------------------------------------------------

            yield scrapy.Request(
                url=next_page,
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
                    "product_count": product_count,
                },
                dont_filter=True,
            )

            # --------------------------------------------------
            # NO MORE PAGES
            # --------------------------------------------------

        else:

            print("NO MORE PAGES", flush=True)
            print("CRAWLING FINISHED", flush=True)
            # exit()

            # --------------------------------------------------
            # GET CATEGORY DATA
            # --------------------------------------------------

            cat_id = response.meta["cat_id"]
            category_url = response.meta["category_url"]
            category_table = response.meta["category_table"]
            currentversion = response.meta["currentversion"]
            product_count = response.meta["product_count"]
            site_code = response.meta["site_code"]

            print("FINAL PRODUCT COUNT:", product_count, flush=True)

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

    def product_parse(self, response):
        print("###############PRODUCT_PARSE#####################")
        print("product_url:", response.url)
        product_url = response.url

        print("\n======================================")
        print("PPCURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        # print("STATUS:", response.text)
        print("======================================")

        title = product_url = image = product_id = description = brand = offers = (
            price
        ) = availability = is_available = ProductCodeName = ProductCodevalue = (
            was_price
        ) = rating = noof_rating = nutrition = ingredients = None

        cat_id = response.meta["cat_id"]
        category_name = response.meta["category_name"]
        category_url = response.meta["category_url"]
        currentversion = response.meta["currentversion"]
        site_id = response.meta["site_id"]
        site_code = response.meta["site_code"]
        usdequal = response.meta["usdequal"]
        category_table = response.meta["category_table"]
        print("########################################Product_parse_page")
        # exit()

        json_ld_list = response.xpath(
            '//script[@type="application/ld+json"]/text()'
        ).getall()

        for json_text in json_ld_list:

            try:
                data = json.loads(json_text)

                if data.get("@type") != "Product":
                    continue

                # PRODUCT DETAILS
                title = data.get("name")
                image = data.get("image")
                description = data.get("description")
                product_id = data.get("sku")
                ProductCodevalue = data.get("mpn")
                if not product_id:
                    product_id = ProductCodevalue

                # BRAND
                brand_data = data.get("brand", {})

                brand = (
                    brand_data.get("name")
                    if isinstance(brand_data, dict)
                    else brand_data
                )

                # OFFERS
                offers = data.get("offers", {})

                if isinstance(offers, list):
                    offers = offers[0] if offers else {}

                price = offers.get("price")
                # currency = offers.get("priceCurrency")
                availability = offers.get("availability")
                product_url = offers.get("url") or response.url
                # price_valid_until = offers.get("priceValidUntil")

                # SELLER
                # seller_data = offers.get("seller", {})

                # seller = (
                #     seller_data.get("name")
                #     if isinstance(seller_data, dict)
                #     else seller_data
                # )

                # AVAILABILITY
                is_available = 1 if availability and "InStock" in availability else 2
                ProductCodeName = "mpn"
                price = (
                    float(re.sub(r"[^\d.]", "", str(price).replace(",", "")))
                    if price is not None and str(price).strip()
                    else None
                )
                if not description or not description.strip():
                    description = f"{title} - {product_id}"

                # ==================================================
                # INGREDIENTS
                # ==================================================

                ingredients = ""

                ingredients_match = re.search(
                    r"INGREDIENTS\s*:\s*(.*?)(?=NUTRITION FACTS|$)",
                    description,
                    re.IGNORECASE | re.DOTALL,
                )

                if ingredients_match:
                    ingredients = ingredients_match.group(1).strip()

                # ==================================================
                # NUTRITION INFORMATION
                # ==================================================

                nutrition = ""

                nutrition_match = re.search(
                    r"NUTRITION FACTS\s*(.*)", description, re.IGNORECASE | re.DOTALL
                )

                if nutrition_match:
                    nutrition = nutrition_match.group(1).strip()

                print("TITLE:", title)
                print("PRICE:", price)
                print("URL:", product_url)
                print("IMAGE:", image)
                print("was_price:", was_price)
                print("SKU:", product_id)
                print("ProductCodeName:", ProductCodeName)
                print("ProductCodevalue:", ProductCodevalue)
                print("BRAND:", brand)
                print("RATING:", rating)
                print("TOTAL RATINGS:", noof_rating)
                print("DESCRIPTION:", description)
                print("IS_AVAILABLE:", is_available)
                # print("MULTI IMAGES:", multiimages)
                print("Ingredients:", ingredients)
                print("Nutrition :", nutrition)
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
                item["brand"] = brand
                item["rating"] = rating
                item["product_rating"] = rating
                item["product_total_ratings"] = noof_rating
                item["description"] = description
                item["cat_id"] = cat_id
                item["category_name"] = category_name
                item["category_url"] = category_url
                item["currentversion"] = currentversion
                item["site_id"] = site_id
                item["site_code"] = site_code
                item["usdequal"] = usdequal
                item["category_table"] = category_table
                item["is_available"] = is_available
                # item["multiimages"] = multiimages
                item["ingredients"] = ingredients
                item["nutrition"] = nutrition

                yield item

            except (json.JSONDecodeError, TypeError, AttributeError) as e:
                print("JSON ERROR:", e)
                continue

    def existing_product(self, response, product, productid, url, sku):

        print("\n======================================")
        print("PPCURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        # print("STATUS:", response.text)
        print("PRODUCT:", product)
        print("Product ID:", productid)
        print("Product URL:", url)
        print("SKU:", sku)
        print("======================================")
        # exit()
        title = product_url = image = product_id = price = was_price = None

        cat_id = response.meta["cat_id"]
        category_name = response.meta["category_name"]
        category_url = response.meta["category_url"]
        currentversion = response.meta["currentversion"]
        site_id = response.meta["site_id"]
        site_code = response.meta["site_code"]
        usdequal = response.meta["usdequal"]
        category_table = response.meta["category_table"]
        print("########################################existing_product_page")
        print("pending this code")
        # exit()

        title = (
            response.xpath('//h3[contains(@class, "card__heading")]/text()')
            .get(default="")
            .strip()
        )

        price = (
            response.xpath('//span[contains(@class, "price")]/text()')
            .get(default="")
            .strip()
        )

        product_url = response.xpath(
            '//li[contains(@class, "product-grid__item")]//a[1]/@href'
        ).get()

        product_url = response.urljoin(product_url) if product_url else url

        # SKU / VARIANT ID
        sku = (
            response.xpath('//input[@name="id" and contains(@id, "variant-id")]/@value')
            .get(default="")
            .strip()
        )

        product_id = sku

        # PRODUCT IMAGE
        image = response.xpath('//img[contains(@class, "primary-image")]/@src').get()

        if image:
            image = response.urljoin(image)

        print("TITLE:", title)
        print("PRICE:", price)
        print("URL:", product_url)
        print("IMAGE:", image)
        print("was_price:", was_price)
        print("SKU:", product_id)
        print("cat_id:", cat_id)
        print("category_name:", category_name)
        print("category_url:", category_url)
        print("currentversion:", currentversion)
        print("site_id:", site_id)
        print("site_code:", site_code)
        print("usdequal:", usdequal)
        print("category_table:", category_table)
        # exit()

        item = ProductItem()

        item["title"] = title
        item["price"] = price
        item["link"] = product_url
        item["image"] = image
        item["was_price"] = was_price
        item["sku"] = product_id
        item["cat_id"] = cat_id
        item["category_name"] = category_name
        item["category_url"] = category_url
        item["currentversion"] = currentversion
        item["site_id"] = site_id
        item["site_code"] = site_code
        item["usdequal"] = usdequal
        item["category_table"] = category_table

        yield item
