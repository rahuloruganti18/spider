import scrapy
import json
from ...items import ProductItem
import chompjs

import sys
import pyodbc
import re

# from scrapy_playwright.page import PageMethod

from ...database import site_config
from ...database.db import get_connection
from ...database.site_config import get_site_config
from ...database.site_config import get_conversion_rate


class AmzitproductsSpider(scrapy.Spider):
    name = "amzitproducts"
    allowed_domains = ["www.amazon.it"]
    start_urls = [
        "https://www.amazon.it/-/en/s?rh=n%3A1571289031%2Cn%3A4327087031%2Cn%3A4327107031&dc&qid=1790579995&s=popularity-rank&fs=true"
    ]
    domain = "https://www.amazon.it"

    headers = {
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
        "accept-language": "en-US,en;q=0.9",
        "Upgrade-Insecure-Requests": "1",
        "sec-ch-ua": '"Microsoft Edge";v="153", "Not_A Brand";v="8", "Chromium";v="153"',
        "sec-ch-ua-platform": '"Windows"',
        "Cookie": "i18n-prefs=USD; lc-main=en_US; session-id=139-4609558-9885509; session-id-time=2082787201l; skin=noskin; csm-sid=988-5509123-4560955; ubid-main=131-8957462-8835509;",
    }

    custom_settings = {
        "TWISTED_REACTOR": "twisted.internet.asyncioreactor.AsyncioSelectorReactor",
        "DOWNLOAD_HANDLERS": {
            "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
            "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        },
        "USER_AGENT": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36 Edg/153.0.0.0",
        "ROBOTSTXT_OBEY": False,
        "PLAYWRIGHT_FALLBACK": False,
        "DOWNLOAD_DELAY": 3,
    }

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
        site_id = 978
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
        sql = f"SELECT SubCategoryID,SubCategoryName,SubCategoryURL,CurrentVersion FROM {category_table} WITH (NOLOCK) WHERE SubCategoryID NOT IN (SELECT ParentCategoryID FROM {category_table} WHERE ParentCategoryID IS NOT NULL) AND PriceICCategoryID IS NOT NULL AND SubCategoryName NOT LIKE '%all%' ORDER BY SubCategoryID"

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
                headers=self.headers,
                meta={
                    "playwright": True,
                    "playwright_include_page": True,
                    "cat_id": cat_id,
                    "category_name": category_name,
                    "category_url": category_url,
                    "currentversion": currentversion,
                    "site_id": site_id,
                    "site_code": site_code,
                    "usdequal": usdequal,
                    "category_table": category_table,
                },
                callback=self.parse,
                dont_filter=True,
            )

        cursor.close()
        connection.close()

    async def parse(self, response):
        print("\n======================================")
        print("CURRENT PAGE:", response.url)
        print("STATUS:", response.status)
        print("======================================")

        meta = response.meta
        cat_id = meta["cat_id"]
        category_name = meta["category_name"]
        category_url = meta["category_url"]
        currentversion = meta["currentversion"]
        site_id = meta["site_id"]
        site_code = meta["site_code"]
        usdequal = meta["usdequal"]
        category_table = meta["category_table"]
        page = meta.get("playwright_page")

        # keep the count read on the first page of the category
        product_count = meta.get("product_count")
        if not product_count:
            raw_count = response.xpath(
                './/h2[@class="a-size-base a-spacing-small a-spacing-top-small a-text-normal"]//span/text()'
            ).get()
            if raw_count is not None:
                product_count = (
                    raw_count.split("over")[-1]
                    .replace("results for", "")
                    .replace("results", "")
                    .strip()
                )
            else:
                product_count = ""
        print("PRODUCT COUNT:", product_count)

        response_data = response.xpath(
            './/div[@class="s-main-slot s-result-list s-search-results sg-row"]//div[@data-component-type="s-search-result"]'
        )

        for data in response_data:
            product_id = data.xpath(".//@data-asin").get()
            if not product_id:
                continue

            try:
                product_title = (
                    data.xpath(
                        './/h2[@class="a-size-base-plus a-spacing-none a-color-base a-text-normal"]/span/text()'
                    )
                    .get()
                    .strip()
                )
            except Exception:
                product_title = ""

            img_url = data.xpath(".//img/@src").get() or ""
            desc = data.xpath(
                './/div[@class="a-row a-size-base a-color-secondary"]//span/text()'
            ).get()
            if desc is None:
                desc = product_title + " with " + product_id

            try:
                rating = (
                    data.xpath(
                        './/div[@data-cy="reviews-block"]//div[@class="a-row a-size-small"]//span/text()'
                    )
                    .get()
                    .strip()
                )
            except Exception:
                rating = ""

            try:
                num_of_rating = (
                    data.xpath(
                        './/div[@data-cy="reviews-block"]//a[@class="a-link-normal s-underline-text s-underline-link-text null s-link-style"]/@aria-label'
                    )
                    .get()
                    .replace("ratings", "")
                    .replace(",", "")
                    .strip()
                )
            except Exception:
                num_of_rating = ""

            href = data.xpath('.//a[@class="a-link-normal s-no-outline"]/@href').get()
            product_url = self.domain + href if href else ""

            try:
                final_price = data.xpath(
                    './/span[@class="a-price"]/span[@class="a-offscreen"]/text()'
                ).get()
                if final_price:
                    final_price = (
                        final_price.strip()
                        .replace(",", "")
                        .replace("$", "")
                        .replace("INR", "")
                        .replace("€", "")
                        .strip()
                    )
                else:
                    final_price = ""
            except Exception:
                final_price = ""
            print(
                "---------------------------final_price------------------------------------"
            )
            print(final_price)
            try:
                unit_price = (
                    data.xpath(
                        './/span[@class="a-price a-text-price"]/span[@class="a-offscreen"]/text()'
                    )
                    .get()
                    .replace(",", "")
                    .replace("$", "")
                    .replace("INR", "")
                    .strip()
                )
            except Exception:
                unit_price = ""

            ProductCodeName = "SKU"
            ProductCodevalue = product_id

            item = ProductItem()
            item["title"] = product_title
            item["price"] = final_price
            item["unitprice"] = unit_price
            item["link"] = product_url
            item["image"] = img_url
            item["sku"] = product_id
            item["ProductCodeName"] = ProductCodeName
            item["ProductCodevalue"] = ProductCodevalue
            # item['brand'] = ""
            item["rating"] = rating
            item["product_rating"] = rating
            item["product_total_ratings"] = num_of_rating
            item["description"] = desc
            # item['ingredients'] = ""
            # item['multiimage_url'] = ""
            # item['qty'] = ""
            item["cat_id"] = cat_id
            item["category_name"] = category_name
            item["category_url"] = category_url
            item["currentversion"] = currentversion
            item["site_id"] = site_id
            item["site_code"] = site_code
            item["usdequal"] = usdequal
            item["category_table"] = category_table

            yield item

            # yield scrapy.Request(url=product_url, headers=self.headers ,callback=self.product_parse,
            #  meta={
            #     "playwright": True,
            #     "playwright_include_page": True,

            #         "cat_id": cat_id,
            #         "category_name": category_name,
            #         "category_url": product_url,
            #         "currentversion": currentversion,
            #         "site_id": site_id,
            #         "site_code": site_code,
            #         "usdequal": usdequal,
            #         "category_table": category_table,
            #         "product_id":product_id,
            #         "product_title":product_title,
            #         "img_url":img_url,
            #         "rating":rating,
            #         "num_of_rating":num_of_rating,
            #         "final_price":final_price,
            #         "unit_price":unit_price,
            #         })

        next_page = response.xpath(
            './/span[@class="s-pagination-strip"]//a[starts-with(@aria-label,"Go to next page")]/@href'
        ).get()
        print(next_page)
        if next_page is not None:
            next_page_url = self.domain + next_page
            print("scraping page:", next_page_url)

            try:
                yield response.follow(
                    url=next_page_url,
                    headers=self.headers,
                    meta={
                        "playwright": True,
                        "playwright_include_page": True,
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
                    callback=self.parse,
                    dont_filter=True,
                )

            except:
                pass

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
            cursor.execute(sql, values)
            connection.commit()

            # CLOSE DATABASE
            cursor.close()
            connection.close()

        if page:
            await page.close()

        # async def product_parse(self, response):
        #     print(response.url)
        #     print('---------------------------------------------------------------')
        #     print('product_url:', response.url)
        #     product_url=response.url
        #     page = response.meta.get("playwright_page")

        #     print("\n======================================")
        #     print("CURRENT PAGE:", response.url)
        #     print("STATUS:", response.status)
        #     # print("STATUS:", response.text)
        #     print("======================================")

        #     cat_id = response.meta["cat_id"]
        #     category_name = response.meta["category_name"]
        #     category_url = response.meta["category_url"]
        #     currentversion = response.meta["currentversion"]
        #     site_id = response.meta["site_id"]
        #     site_code = response.meta["site_code"]
        #     usdequal = response.meta["usdequal"]
        #     category_table = response.meta["category_table"]
        #     print("########################################page")

        #     product_id = response.meta["product_id"]
        #     product_title = response.meta["product_title"]
        #     img_url = response.meta["img_url"]
        #     rating = response.meta["rating"]
        #     num_of_rating = response.meta["num_of_rating"]
        #     final_price = response.meta["final_price"]
        #     unit_price = response.meta["unit_price"]
        #     # if product_title == "":

        #     #     try:
        #     #         product_title=response.xpath('.//span[@id="productTitle"]/text()').get().replace('{',' ').replace('}','').strip().replace('\n','').replace('"','').replace("'","").strip().encode('ascii', 'ignore').decode('ascii').replace("'","").replace("'","").replace('*','').strip()
        #     #         # print(product_title)

        #     #     except:
        #     #         product_title=''
        #     #     print(product_title)
        #     #     final_price = response.xpath('.//span[contains(@class, "apex-pricetopay-value")]//span[contains(@class, "a-offscreen")]/text()').get().replace(',','.').replace('€','')
        #     #     print(final_price)
        #     #     # 2. MRP / List Price (Extracts "48.98")
        #     #     mrp_price = response.xpath('(.//p[@id="pqv-price-list-price"]//span[contains(@class, "a-text-strike")])[1]/text()').re_first(r'\d+\.\d+')
        #     #     print(mrp_price)
        #     #     # 3. Unit Price (Extracts "$25.64 / fluid ounce")
        #     #     try:
        #     #         unit_price = response.xpath('(.//p[contains(@class, "a-spacing-small")])[1]/text()').re_first(r'\(\s*([^)]+)\s*\)').replace('$','')
        #     #     except:
        #     #         unit_price=""
        #     #     print(unit_price)

        #     try:
        #         company_name=response.xpath('.//div[@class="a-section a-spacing-none"]/a[@class="a-link-normal"]/text()').get().replace('Brand:','').strip().replace('Visit the','').replace('Store','').replace('\n','').replace('"','').replace("'","").strip().encode('ascii', 'ignore').decode('ascii').replace("'","").replace("'","").replace('*','').strip()
        #     except:
        #         company_name=''
        #     print(company_name)

        #     size = response.xpath('//span[@id="inline-twister-expanded-dimension-text-size_name"]/text()').get()
        #     if size:
        #         size= size.strip()
        #     print(size)

        #     img_data=response.xpath('.//div[@id="altImages"]//li')
        #     multi_img_url=[]
        #     for imgs in img_data:
        #         multi_img=imgs.xpath('.//img/@src').get()
        #         if multi_img:
        #             img_src=multi_img.split('/')[-1].split('.')[-3]
        #         full_url ='https://m.media-amazon.com/images/I/'+str(img_src)+'.SX700_SY700.jpg'
        #         print(full_url )
        #         multi_img_url.append(full_url )

        #     final_joined_string = "|".join(multi_img_url)
        #     print(final_joined_string)

        #     ingredients = response.xpath('//h4[contains(text(), "Ingredients")]/following-sibling::p/text()').get()
        #     if ingredients:
        #         ingredients = ingredients.strip()
        #     print(ingredients)

        #     print('-----------------desc-------------------------')
        #     # 1. Parse Top Highlights
        #     top_highlights = response.xpath('//div[@id="topHighlight"]//tr')
        #     highlights_list = []
        #     for row in top_highlights:
        #         label = row.xpath('.//td//span/text()').get(default="").strip()
        #         value = row.xpath('.//td//span/text()').get(default="").strip()
        #         if label and value:
        #             highlights_list.append(f"<strong>{label}:</strong> {value}<br>")
        #     highlights_text = "<h3>Top Highlights</h3> " + " ".join(highlights_list)

        #     # 2. Parse About This Item
        #     bullets = response.xpath('//div[@id="feature-bullets"]//li//span/text()').getall()
        #     bullets_list = [b.strip() for b in bullets if b.strip()]
        #     about_text = "<h3>About This Item</h3> <ul> " + " ".join(f"<li>{bullet}</li>" for bullet in bullets_list) + " </ul>"

        #     # 3. Parse Features & Specs
        #     specs = response.xpath('//div[@id="features_and_specs"]//tr')
        #     specs_list = []
        #     for row in specs:
        #         label = row.xpath('.//th/text()').get(default="").strip()
        #         value = row.xpath('.//td/text()').get(default="").strip()
        #         if label:
        #             specs_list.append(f"<strong>{label}:</strong> {value}<br>")
        #     specs_text = "<h3>Features & Specs</h3> " + " ".join(specs_list)

        #     # 4. Parse Item Details
        #     detail_rows = response.xpath('//div[contains(@id, "detailBullets") or contains(@class, "detail-bullets")]//li | //div[@id="productDetails_techSpec_section_1"]//tr | //div[contains(@class, "voyager-ns-desktop-expander")]//table//tr')
        #     details_list = []
        #     for row in detail_rows:
        #         label = row.xpath('.//th/text() | .//span[contains(@class, "a-text-bold")]/text()').get(default="").strip()
        #         value = row.xpath('.//td/text() | .//span[not(contains(@class, "a-text-bold"))]/text()').get(default="").strip()

        #         label = label.replace(":", "").strip()
        #         if label and value and "Item details" not in label:
        #             details_list.append(f"<strong>{label}:</strong> {value}<br>")
        #     details_text = "<h3>Item Details</h3> " + " ".join(details_list)

        #     # 5. Consolidate into a Single Text Line
        #     single_field_data = f"{highlights_text} {about_text} {specs_text} {details_text}".strip()
        #     # Safety step: replace any accidental leftover newlines or double-spaces
        #     single_field_data = " ".join(single_field_data.split())
        #     if single_field_data == "<h3>Top Highlights</h3> <h3>About This Item</h3> <ul> </ul> <h3>Features & Specs</h3> <h3>Item Details</h3>":
        #         single_field_data=""

        #     print('single_field_data', single_field_data)

        #     item = ProductItem()
        #     item["title"] = product_title
        #     item["price"] = final_price
        #     item['unitprice']= unit_price
        #     item["link"] = product_url
        #     item["img"] = img_url
        #     item["sku"] = product_id
        #     item['brand']= company_name
        #     item['rating']= rating
        #     item['product_rating'] = rating
        #     item['product_total_ratings'] = num_of_rating
        #     item['description']= single_field_data
        #     item['ingredients']=ingredients
        #     item['multiimages']=final_joined_string
        #     item['qty']= size
        #     item["cat_id"] = response.meta["cat_id"]
        #     item["category_name"] = response.meta["category_name"]
        #     item["category_url"] = response.meta["category_url"]
        #     item["currentversion"] = response.meta["currentversion"]
        #     item["site_id"] = response.meta["site_id"]
        #     item["site_code"] = response.meta["site_code"]
        #     item["usdequal"] = response.meta["usdequal"]
        #     item["category_table"] = response.meta["category_table"]

        #     yield item

        if page:
            await page.close()
