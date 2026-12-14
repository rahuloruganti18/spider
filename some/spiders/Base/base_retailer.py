import scrapy
import pyodbc
import datetime
import os
import re

from ...items import ProductItem, CategoryDetailsItem
from ...database.db import get_connection
from ...database.site_config import get_site_config, get_conversion_rate


class BaseRetailerSpider(scrapy.Spider):

    site_id = None

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        site = get_site_config(self.site_id)

        self.site_code = site["site_code"]
        self.category_table = site["category_table"]
        self.products_table = site["products_table"]
        self.archive_table = site["archive_table"]

        log_date = datetime.datetime.now().strftime("%Y-%m-%d")

        log_dir = rf"C:\Logs\{self.site_code}"
        os.makedirs(log_dir, exist_ok=True)

        self.log_file_path = os.path.join(
            log_dir, f"product_update_errors_{log_date}.log"
        )

    # ==================================================
    # COMMON START FUNCTION
    # ==================================================

    async def start(self):

        connection = get_connection()
        cursor = connection.cursor()

        try:

            query = f"""SELECT TOP 1 RecordDate, Version FROM {self.archive_table} WITH (NOLOCK) ORDER BY RecordDate DESC"""

            try:
                cursor.execute(query)
                row = cursor.fetchone()

                currentversion = row.Version + 1 if row else 1

            except pyodbc.ProgrammingError as e:

                if "Invalid object name" in str(e):
                    currentversion = 1
                else:
                    raise

            usdequal = get_conversion_rate(self.site_code)

            sql = f"""SELECT SubCategoryID, SubCategoryName, SubCategoryURL, CurrentVersion FROM {self.category_table} WITH (NOLOCK)WHERE SubCategoryID NOT IN (SELECT ParentCategoryID FROM {self.category_table} WHERE ParentCategoryID IS NOT NULL) AND PriceICCategoryID IS NOT NULL AND SubCategoryName NOT LIKE '%all%' ORDER BY SubCategoryID"""

            cursor.execute(sql)
            rows = cursor.fetchall()
            print("TOTAL CATEGORY URLS:", len(rows))
            # exit()

        finally:
            cursor.close()
            connection.close()

        self.currentversion = currentversion

        for row in rows:

            cat_id = row[0]
            category_name = row[1]
            category_url = row[2]
            category_version = row[3]

            if not category_url:
                continue

            if category_version is not None and category_version >= currentversion:
                continue

            yield scrapy.Request(
                url=category_url,
                callback=self.parse,
                meta={
                    "cat_id": cat_id,
                    "category_name": category_name,
                    "category_url": category_url,
                    "currentversion": currentversion,
                    "site_id": self.site_id,
                    "site_code": self.site_code,
                    "usdequal": usdequal,
                    "category_table": self.category_table,
                    "handle_httpstatus_all": True,
                    "product_count": 0,
                },
                dont_filter=True,
            )

    # ==================================================
    # RETAILER-SPECIFIC METHODS
    # ==================================================

    def get_product_elements(self, response):
        raise NotImplementedError

    def get_product_count(self, response):
        raise NotImplementedError

    def get_next_page(self, response):
        raise NotImplementedError

    def extract_product(self, response):
        raise NotImplementedError

    # ==================================================
    # COMMON CATEGORY PARSE
    # ==================================================

    def parse(self, response):

        print("CATEGORY:", response.url)

        meta = response.meta

        connection = get_connection()
        cursor = connection.cursor()

        product_urls = []

        try:

            product_elements = self.get_product_elements(response)

            for product in product_elements:

                url = self.get_product_url(response, product)

                if not url:
                    continue

                url = response.urljoin(url)

                cursor.execute(
                    f"""SELECT ProductId, description, Version, SKU FROM {self.products_table} WHERE ProductURL = ?""",
                    (url,),
                )

                record = cursor.fetchone()

                if record and record[2] == meta["currentversion"]:
                    continue

                if record and record[0] and record[1] and record[1].strip():

                    yield from self.existing_product(response, product, url, record[3])

                else:
                    product_urls.append(url)

        finally:
            cursor.close()
            connection.close()

        # New product requests

        for url in product_urls:

            yield scrapy.Request(
                url=url, callback=self.product_parse, meta=meta.copy(), dont_filter=True
            )

        # Pagination

        product_count = self.get_product_count(response)

        next_page = self.get_next_page(response)

        if next_page:

            yield scrapy.Request(
                url=response.urljoin(next_page),
                callback=self.parse,
                meta={**meta, "product_count": product_count},
                dont_filter=True,
            )

        else:

            item = CategoryDetailsItem()

            item["cat_id"] = meta["cat_id"]
            item["category_url"] = meta["category_url"]
            item["category_table"] = meta["category_table"]
            item["currentversion"] = meta["currentversion"]
            item["product_count"] = product_count
            item["site_code"] = meta["site_code"]

            yield item

    # ==================================================
    # PRODUCT URL EXTRACTION
    # ==================================================

    def get_product_url(self, response, product):
        return product.xpath(".//a/@href").get()

    # ==================================================
    # COMMON PRODUCT PARSE
    # ==================================================

    def product_parse(self, response):

        product_data = self.extract_product(response)
        # print("PRODUCT DATA:", product_data)
        # exit()

        if not product_data:
            return

        item = ProductItem()

        for key, value in product_data.items():
            item[key] = value

        meta = response.meta

        item["cat_id"] = meta["cat_id"]
        item["category_name"] = meta["category_name"]
        item["category_url"] = meta["category_url"]
        item["currentversion"] = meta["currentversion"]
        item["site_id"] = meta["site_id"]
        item["site_code"] = meta["site_code"]
        item["usdequal"] = meta["usdequal"]
        item["category_table"] = meta["category_table"]

        yield item

    # ==================================================
    # EXISTING PRODUCT
    # ==================================================

    def existing_product(self, response, product, url, sku):

        product_data = self.extract_existing_product(response, product, url, sku)

        if not product_data:
            return

        item = ProductItem()

        for key, value in product_data.items():
            item[key] = value

        meta = response.meta

        item["cat_id"] = meta["cat_id"]
        item["category_name"] = meta["category_name"]
        item["category_url"] = meta["category_url"]
        item["currentversion"] = meta["currentversion"]
        item["site_id"] = meta["site_id"]
        item["site_code"] = meta["site_code"]
        item["usdequal"] = meta["usdequal"]
        item["category_table"] = meta["category_table"]

        yield item
