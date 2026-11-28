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

    print("######## EXAMPLE MAKEUPUA FILE LOADED ########")

    name = "makeup_prod1"
    # allowed_domains = ["https://makeup.ua/ua/"]
    # start_urls = ["https://makeup.ua/ua/"]
    # start_urls = ["https://makeup.ua/shop/v1/categories/2419/products/?offset=0"]

    custom_settings = {
        "COOKIES_ENABLED": False,  # so your 'cookie' header is sent as-is
        "CONCURRENT_REQUESTS": 1,
        "DOWNLOAD_DELAY": 0.5,
        "HTTPERROR_ALLOW_ALL": True,  # let callbacks see 403/202 responses
    }

    headers = {
        "accept": "*/*",
        "accept-language": "ru",
        "authorization": "",
        "baggage": "sentry-environment=production,sentry-release=1.4.14,sentry-public_key=55c57611ad9b9401c9b44527ccb7f7ca,sentry-trace_id=9cd9df41c59a42adbff691b519501fde,sentry-sampled=false,sentry-sample_rand=0.7611906353576722,sentry-sample_rate=0.01",
        "cf-ipcountry": "",
        "cloudfront-viewer-country": "IN",
        "priority": "u=1, i",
        "referer": "https://makeup.com.ua/categorys/5392/",
        "sec-ch-ua": '"Google Chrome";v="155", "Chromium";v="155", "Not(A:Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "sentry-trace": "9cd9df41c59a42adbff691b519501fde-b7ce51f6f26a69e3-0",
        "session": "fHW5o1105icIfUPCSkm1TRJhz4RpO7hpfZliUw5B",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36",
        "x-analytics-id": "9c5654a2-9a12-4d76-b510-a8f3f431feae",
        "x-forwarded-for": "140.82.201.104, 15.158.250.77",
        "x-forwarded-user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36",
        "cookie": "abTestUserPseudoId=a6fb48ef-67ea-4850-997e-1c041691a471; PHPSESSID=fHW5o1105icIfUPCSkm1TRJhz4RpO7hpfZliUw5B; token=; _gcl_au=1.1.263427635.1793865613; _ga=GA1.1.1455237618.1793865614; _fbp=fb.2.1793865615540.223971249449750; _tt_enable_cookie=1; _ttp=01M6NBJ3F3JR16T5SER1HGYNA7_.tt.2.1793865616867; accepted=true; checkout_expected_session_id=fHW5o1105icIfUPCSkm1TRJhz4RpO7hpfZliUw5B; _clck=3jmrm3%5E2%5Egb2%5E0%5E2500; aws-waf-token=672cb4b8-9bc0-4707-9a53-5a1445db43c7:CQoAkBOIRqRQWAAA:dg2+QplRE85OtwePgi69cUyBzo/H0VRECKCdJjGAydDHh8hHldqxenHY5zbx4n2vTBg988fMdC/3BohfL0DDRbTXbcgDZ7mpuYiRlgSOaXyShoMol46I92nj7MpKFrDIFSfrCcBmt9S0UE1Vy/KTn4uL+OzmAlj8BBPEgZD2up0Jq4U4XaFvj+1LSq/XDDc1dM9Phe8VNe9jxHM06MNvG1yUT3Nx2QDZoT+qR2E574+1sAWjW4TbXPr4Wlofx9Up9OuBwoGVejJGU85Y+GgbVGx8wTZdFGI9/irS; _clsk=iwcovu%5E1794377561873%5E3%5E1%5Ef.clarity.ms%2Fcollect; _ga_NDJ649CQM1=GS2.1.s1794377389$o3$g1$t1794377570$j44$l0$h1986153603; ttcsid_C10AB63M56Q7UP18A7B0=1794377389625::vczfB036Z2vKkVqxJIyZ.3.1794377577219.1; ttcsid=1794377389626::2YD0cR34PqVBoV45kCec.3.1794377577219.0::1.187537.171826::187390.1.208.14749::187650.49.14396",
    }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.site_id = 1146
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
            category_url = category_url.replace(
                "https://makeup.com.ua/categorys/",
                "https://makeup.com.ua/shop/v1/categories/",
            )
            category_url = category_url + "products/?offset=0"

            yield scrapy.Request(
                url=category_url,
                headers=self.headers,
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
            # product_elements = response.xpath(
            #     '//li[contains(@class, "product") and contains(@class, "ast-archive-post")]'
            # )

            json_data = json.loads(response.text)
            product_count = json_data["total"]
            product_elements = json_data["products"]
            product_urls = []

            for product in product_elements:

                if product.get("@type") != "Product":
                    continue
                product_url = "https://makeup.com.ua/shop/v1/products/" + str(
                    product["id"]
                )
                print(product_url)

                if not url:
                    continue

                url = response.urljoin(url)
                print("PRODUCT URL:", url)
                # exit()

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
                    with open(self.log_file_path, "a", encoding="utf-8") as log_file:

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
                    with open(self.log_file_path, "a", encoding="utf-8") as log_file:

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

        product_count = response.xpath(
            '//p[contains(@class, "woocommerce-result-count")]/text()'
        ).re_first(r"od\s+(\d+)")

        product_count = int(product_count) if product_count else 0

        print("TOTAL PRODUCTS:", product_count, flush=True)

        next_page = response.xpath('//link[@rel="next"]/@href').get()
        next_page = response.xpath(
            '//nav[contains(@class, "woocommerce-pagination")]//a[contains(@class, "next")]/@href'
        ).get()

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

        multiimages = response.xpath(
            '//img[contains(@class,"wcgs-slider-image-tag")]/@data-image'
        ).getall()

        multiimages = "|".join(
            dict.fromkeys(
                img if img.startswith("http") else "https:" + img
                for img in multiimages
                if img
            )
        )

        json_ld_list = response.xpath(
            '//script[@type="application/ld+json"]/text()'
        ).getall()

        for json_text in json_ld_list:
            try:
                data = json.loads(json_text)

                # Process only Product JSON
                if data.get("@type") != "Product":
                    continue

                title = data.get("name")
                product_url = data.get("url")
                image = data.get("image")
                product_id = data.get("sku")
                description = data.get("description")
                brand = data.get("brand", {}).get("name")

                offers = data.get("offers", [])
                if offers:
                    price = offers[0].get("price")
                    availability = offers[0].get("availability")
                else:
                    price = None
                    is_available = None

                is_available = 1 if "InStock" in availability else 2

                ProductCodeName = "SKU"
                ProductCodevalue = product_id
                ProductCodevalue = (
                    str(product_id).strip() if product_id is not None else ""
                )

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

                yield item

            except json.JSONDecodeError:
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
        print("Done this code")
        # exit()

        title = (
            response.xpath(
                '//h2[contains(@class,"woocommerce-loop-product__title")]/text()'
            )
            .get(default="")
            .strip()
        )

        price = (
            response.xpath(
                '//span[contains(@class,"woocommerce-Price-amount")]//bdi/text()'
            )
            .get(default="")
            .strip()
        )

        product_url = response.xpath(
            '//a[contains(@class,"woocommerce-loop-product__link")]/@href'
        ).get()

        product_url = response.urljoin(product_url) if product_url else url

        product_id = (
            response.xpath(
                '//a[contains(@class,"add_to_cart_button")]/@data-product_sku'
            )
            .get(default="")
            .strip()
        )

        if not product_id:
            product_id = sku

        image = response.xpath('//img[contains(@class,"wp-post-image")]/@src').get()

        if image:
            image = image.replace("-300x300", "")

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
        exit()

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
