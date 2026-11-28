import scrapy
from ...items import ProductItem, CategoryDetailsItem
import pyodbc
import json
import datetime
import os
import re
import math

from ...database.db import get_connection
from ...database.site_config import get_site_config
from ...database.site_config import get_conversion_rate


class ExampleSpider(scrapy.Spider):

    print("######## EXAMPLE REAL COSMETICS FILE LOADED ########")

    name = "lidlus_prod"
    # allowed_domains = ["https://alexandar-cosmetics.ba/"]
    # start_urls = ["https://alexandar-cosmetics.ba/"]

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.site_id = 328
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
                '//ol[contains(@class, "s-product-grid")]/li[div[@data-grid-data]]'
            )

            print("TOTAL PRODUCT ELEMENTS:", len(product_elements), flush=True)
            # exit()

            product_urls = []

            for product_element in product_elements:
                product = product_element.xpath("./div/@data-grid-data").get()

                if product:
                    data = json.loads(product)
                    url = data.get("canonicalUrl")
                    # print(url)

                    if not url:
                        continue

                    url = response.urljoin(url)
                    print("PRODUCT URL:", url)

                    cursor.execute(
                        f"""SELECT productid, description, Version, SKU FROM {products_table} WHERE ProductURL = ?""",
                        (url,),
                    )

                    product_record = cursor.fetchone()
                    if product_record and product_record[2] == currentversion:
                        now = datetime.datetime.now()
                        error_time = now.strftime("%Y-%m-%d %H:%M:%S")
                        error_message = (
                            f"[{error_time}] "
                            f"PRODUCT RECORD IS SAME VERSION - ProductId : {product_record[0]} - ProductVersion : {product_record[2]}"
                        )
                        with open(
                            self.log_file_path, "a", encoding="utf-8"
                        ) as log_file:

                            log_file.write(error_message + "\n")
                        continue

                    if (
                        product_record
                        and product_record[0]
                        and product_record[1]
                        and product_record[1].strip()
                    ):
                        # Existing product with a non-empty description.
                        # Pass the existing listing-page product element.
                        print("Calling existing product function")

                        now = datetime.datetime.now()
                        error_time = now.strftime("%Y-%m-%d %H:%M:%S")
                        error_message = (
                            f"[{error_time}] "
                            f"Calling existing product function - ProductID : {product_record[0]} - ProductVersion : {product_record[2]}"
                        )
                        with open(
                            self.log_file_path, "a", encoding="utf-8"
                        ) as log_file:

                            log_file.write(error_message + "\n")
                        # exit()
                        yield from self.existing_product(
                            response=response,
                            product=product,
                            productid=product_record[0],
                            url=url,
                            sku=product_record[3],
                        )
                    else:
                        # Missing product or empty description
                        product_urls.append(url)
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

        product_count = response.xpath(
            '//span[contains(@class, "s-products-count__label")]/text()'
        ).re_first(r"\d+")

        print("TOTAL PRODUCTS:", product_count, flush=True)

        if product_count > 48:
            pages_count = math.ceil(product_count / 48)

            for page in range(1, pages_count):
                offset = page * 48
                next_page = f"{response.url}&offset={offset}"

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
        ) = rating = noof_rating = None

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

        # ingredients = response.xpath(
        #     "//button[contains(normalize-space(), 'Ingredients')]/following-sibling::div[contains(@class, 'content')]//div[contains(@class, 'metafield-rich_text_field')]//p//text()"
        # ).getall()

        ingredients = response.xpath(
            'normalize-space(//ul[contains(@class,"product-template__collapsible_tab")]//li[.//button[contains(normalize-space(),"Ingredients")]]//div[contains(@class,"metafield-rich_text_field")])'
        ).get()

        ingredients = " ".join(i.strip() for i in ingredients if i.strip())

        json_ld = response.xpath('//script[@type="application/ld+json"]/text()').get()

        if json_ld:
            data = json.loads(json_ld)

            if data.get("@type") == "Product":

                # Common product details
                title = data.get("name")
                product_url = data.get("url")
                image = data.get("image", [])
                image = data.get("image", [])
                image = image[0] if image else None
                description = data.get("description")
                product_id = data.get("sku")

                brand = data.get("brand", {}).get("name")

                multiimages = image

                # Get all variants
                offers = data.get("offers", [])

                if isinstance(offers, dict):
                    offers = [offers]

                for offer in offers:

                    price = offer.get("price")
                    product_url = offer.get("url", product_url)

                    # Variant SKU
                    product_id = offer.get("sku", product_id)

                    is_available = (
                        1 if "InStock" in offer.get("availability", "") else 2
                    )

                    ProductCodeName = "gtin13"
                    ProductCodevalue = offer.get("gtin13")
                    if price is not None:
                        price = float(
                            re.sub(r"[^\d.]", "", str(price).replace(",", ""))
                        )
                    else:
                        price = 0.0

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
                    print("MULTI IMAGES:", multiimages)
                    print("Ingredients:", ingredients)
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
                    item["multiimages"] = multiimages
                    item["ingredients"] = ingredients

                    yield item

    def existing_product(self, response, product, productid, url, sku):

        print("\n======================================")
        print("PPCURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        # print("STATUS:", response.text)
        # print("PRODUCT:", product)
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
        print("Done this code")
        # exit()

        title = product.xpath(
            "normalize-space(.//p[contains(@class, 'product-list-item__name')])"
        ).get()

        price = product.xpath(
            "normalize-space(.//div[contains(@class, 'total--regular')])"
        ).get()

        price = price.replace(" ", "")

        product_url = (
            response.urljoin(
                product.xpath(
                    ".//a[contains(@class, 'product-list-item__details-wrapper')]/@href"
                ).get()
            )
            if product.xpath(
                ".//a[contains(@class, 'product-list-item__details-wrapper')]/@href"
            ).get()
            else None
        )

        image = product.xpath(
            ".//div[contains(@class, 'product-list-item__image-container')]//img/@src"
        ).get()

        was_price = product.xpath(
            "normalize-space(.//div[contains(@class, 'total--old')])"
        ).get()

        product_id = product.xpath("./@data-base-code").get()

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
