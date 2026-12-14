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


class FkinProductsSpider(scrapy.Spider):
    name = "fkin_products"
    allowed_domains = ["www.flipkart.com"]
    start_urls = ["https://www.flipkart.com/"]

    domain = "https://www.flipkart.com"

    headers = {
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "accept-language": "en-US,en;q=0.9",
        "cookie": "Network-Type=4g; T=TI178964432919100155869246936708040561398621998940555993661839491733; K-ACTION=null; ud=1.Fi97cbXq2dHNohHvhwt5IUZRcPmZYebObneAheGaCJ3g02P62K9sJjtYlBSR2tr6M67gt9w7lBvL8Aouco01HEF7zHpO2TSiJKMWFVckJolbTqCvWidG3YYgzaTthtx-kEE5DmxPWEzVS4YVak3-MA; dpr=1.25; rt=null; vh=826; _gcl_au=1.1.1737151466.1790690425; fonts-loaded=en_loaded; isH2EnabledBandwidth=true; h2NetworkBandwidth=9; AMCVS_17EB401053DAF4840A490D4C%40AdobeOrg=1; Network-Type=4g; at=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6ImQ2Yjk5NDViLWZmYTEtNGQ5ZC1iZDQyLTFkN2RmZTU4ZGNmYSJ9.eyJleHAiOjE3OTg1MjY0MTEsImlhdCI6MTc5Njc5ODQxMSwiaXNzIjoia2V2bGFyIiwianRpIjoiN2UyYmMzMDItN2IxZC00OGMwLWIxZjEtNGEyNGY4MGVkMDk4IiwidHlwZSI6IkFUIiwiZElkIjoiVEkxNzg5NjQ0MzI5MTkxMDAxNTU4NjkyNDY5MzY3MDgwNDA1NjEzOTg2MjE5OTg5NDA1NTU5OTM2NjE4Mzk0OTE3MzMiLCJrZXZJZCI6IlZJMkI0OUM0NzVEOENENDY4QUI2NzZDMDA1NjA3NUFFMzAiLCJ0SWQiOiJtYXBpIiwidnMiOiJMTyIsInoiOiJIWUQiLCJtIjp0cnVlLCJnZW4iOjQsImRvbSI6IkZMSVBLQVJUIn0.3my_qN8CVBC3TS7vR5hAWpHWRgSsdz06cKjh0TDIpZ4; qH=c5908e6da2b29bfc; AMCV_17EB401053DAF4840A490D4C%40AdobeOrg=-227196251%7CMCIDTS%7C20797%7CMCMID%7C29214298720136449642877153340079550081%7CMCAAMLH-1796902187%7C12%7CMCAAMB-1797403212%7CRKhpRz8krg2tLO6pguXWp5olkAcUniQYPHaMWWgdJ3xzPWQmdj0y%7CMCOPTOUT-1796805612s%7CNONE%7CMCAID%7CNONE; vw=1536; s_sq=flipkart-prd%3D%2526pid%253Dwww.flipkart.com%25253Asearch%2526pidt%253D1%2526oid%253Dhttps%25253A%25252F%25252Fwww.flipkart.com%25252Fwhite-leaf-herbal-cigarettes-tobacco-nicotine-free-clove-mint-flavour-20ml-%2526ot%253DA; vd=VI2B49C475D8CD468AB676C0056075AE30-1789644331077-15.1796812285.1796808344.157312942; S=d1t10Un9SAEU/Pz8/MD9XRj8/WmBv7bLPa3vHdZ8VmH8GgnSA7J0qOLfcgqa3XN5OF3L0B5LZ4eF7qm5pTik+GCAScQ==; SN=VI2B49C475D8CD468AB676C0056075AE30.TOK171A9EA4641540AEA99D34911F64A403.1796812303886.LO; bm_s=YAAQVZUjF8ZcFFmiAQAAy+5cWgYiWQcg4087BEUxtn3YKe1Dh7PDA06C7q7sg878+lTNK2zufaDimPLBp4LAPfOl/7S8g8akW1n1EE6E+cbi7Dmr3Ig34r7oll4vo5SMFjosqImeEUWWD+AYQuSAgrA8MqzUKuR/3yAeaJjxSzyC5cGfH9RYaRhF7CY9QOEcWZhSiX1m/FCgjGQLCLUQRESmSCDqpF8QB1k8eqviGgId9SHieJdvpuA2uogY2/7omjEckDUVYXR/EZmgabsmmJHK+zA+709SETb453kyiDBUPSrvcyjr4vMbq7rWS5Tnc+GXkzz+7kyyDTPVOUF/1Ikge7UuAXWebHZylz4pDf1sWPP0dZxx+dzbGYOJxxZaeH9v9JUFSyBZvUONKiEgCWBA4P/ZZ3CYAI8OOCDsHlgKAEYOrNGiGhrboUNp5xGauzsOA0mCi8UkW7cXECWBbsjjELNA02RtONHjM3lG7zSLxoLot/jYWrw2uB1xrK4t/kl0xQRTKYvXUzLy0bkEV/0gT3qpwGr0MY3ll8KlL1TUu7PnsQ7LUfZ20rV1Jn+qWcsexSmGZHBCBpRTIONXegk23r5cnQZsc9cHRd/m003WPaS6o5NHajxjdK7d2c9ml/1Nzz8UYZIdrU6Ms7Xk5vRiwPrc7aRo2dvuQpFVul0eJAZonSwbU9iW9vfZbDRnz9NqBuHqYuOFdQ+UeF/N07WZ/U232OdY5CGs6LNlWJRWO1MwftqiOGjutM+AR9bYoWLr40vSS9jTI0wfqawjfKGtURflc9QrWkj2pomS2myZQox5WDvELc/npdQvhxteQOiHTs+8bO14tLHxyOAhNILz+LgV1GdvK1zPKFXB1mVc2yPKCYwlrIoBuw7lhpGfbTq5YHLtfbjsNSAzNY/AfL/2XumurbhLspn8WTKicM+bfWe+VRQYXmzBaGkUYDWeoj20AJwqBpSBXjvhRc+gb1qho2dDq9JRFr9/yHBaWoxRA7ZXrGkMFSSwUbEaPdmz9DuTvqYcUOV+Y1ytgwJp+84eF5SgOwrzbg4GRWIjYBzZVgrMkdk7BGZAcGGAq5Cnvf22oEfjekid; bm_so=393C548BB306E5A78A6BBA3DE2C894B0014EFAB673A4F2018F7CC3C5C27BF3BD~YAAQVZUjF8dcFFmiAQAAy+5cWgo+3NeSq3qVkQyQlDxpeoNgxHC22n9a5VcKIIwFK61G0KNCMOTCWDnTvgxnW4KvW9CGyizAfV05CG7bgKm96ydYObrYqDIoB32iO6IqZVt+6AS9yLTVMIUnZ6/nmyOxwuRbXVA4I40mX0N4HxjQgRWUZcZqG3GWFtMfVmj2PxVMpnb17JdsT4meQVowmEGjFj34GQPp3lHisZ6yRLZyfLn6RrhJY2UuldDL9AElL2TPP3z1SpzYiqwseh4jPTkKfMM09mH4x3xno11HIVO6w9W39xxI58881M674wbg/cmE8OLSwyu8jB6gaw7rNZ+E8eRIUHCRQubeqzZRLLIKJLHZyeCUcu2QtIwU+6bu/k/c50Rr26HEfHsfiXaZa/Jh0RfXsKUgnryfmyjGn1udxL+amErDyV2c26W0yzyEZ2ZIN9mZAyalivuClXGYEsyEFMWSs1b2k9eVGn+9aKVyIQ==~7; bm_lso=393C548BB306E5A78A6BBA3DE2C894B0014EFAB673A4F2018F7CC3C5C27BF3BD~YAAQVZUjF8dcFFmiAQAAy+5cWgo+3NeSq3qVkQyQlDxpeoNgxHC22n9a5VcKIIwFK61G0KNCMOTCWDnTvgxnW4KvW9CGyizAfV05CG7bgKm96ydYObrYqDIoB32iO6IqZVt+6AS9yLTVMIUnZ6/nmyOxwuRbXVA4I40mX0N4HxjQgRWUZcZqG3GWFtMfVmj2PxVMpnb17JdsT4meQVowmEGjFj34GQPp3lHisZ6yRLZyfLn6RrhJY2UuldDL9AElL2TPP3z1SpzYiqwseh4jPTkKfMM09mH4x3xno11HIVO6w9W39xxI58881M674wbg/cmE8OLSwyu8jB6gaw7rNZ+E8eRIUHCRQubeqzZRLLIKJLHZyeCUcu2QtIwU+6bu/k/c50Rr26HEfHsfiXaZa/Jh0RfXsKUgnryfmyjGn1udxL+amErDyV2c26W0yzyEZ2ZIN9mZAyalivuClXGYEsyEFMWSs1b2k9eVGn+9aKVyIQ==~7~1796812370114",
        "priority": "u=0, i",
        "sec-ch-ua": '"Chromium";v="158", "Not.A/Brand";v="24", "Google Chrome";v="158"',
        "sec-ch-ua-arch": '"x86"',
        "sec-ch-ua-full-version": '"158.0.8127.37"',
        "sec-ch-ua-full-version-list": '"Chromium";v="158.0.8127.37", "Not.A/Brand";v="24.0.0.0", "Google Chrome";v="158.0.8127.37"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-model": '""',
        "sec-ch-ua-platform": '"Windows"',
        "sec-ch-ua-platform-version": '"19.0.0"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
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
        site_id = 1290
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
                headers=self.headers,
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

        resp_data = response.xpath(
            './/div[@class="QSCKDh dLgFEE"]//div[@class="RGLWAk"]'
        )
        for prd_data in resp_data:
            product_url = self.domain + prd_data.xpath(".//a/@href").get()
            print(product_url)

            yield scrapy.Request(
                url=product_url,
                headers=self.headers,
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

        next_page = response.xpath('.//link[@id="next-page-link-tag"]/@href').get()
        print("next_page:", next_page)
        if next_page:
            yield response.follow(
                url=next_page,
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
                    "product_count": product_count,
                },
                dont_filter=True,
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

        product_url = response.url
        try:
            mrp_price = (
                response.xpath(
                    './/div[@class="v1zwn21o v1zwn21 _1psv1zeb9 _1psv1ze0 _1psv1zeif"]/text()'
                )
                .get()
                .replace(",", "")
            )
        except:
            mrp_price = ""

        script_data = response.xpath('.//script[@id="jsonLD"]/text()').get()

        # print(script_data)
        json_data = json.loads(script_data)
        # print(json_data)
        for data in json_data:
            title = data["name"]
            description = data["description"]
            img_url = data["image"][0]
            image = " | ".join(data["image"])
            product_id = data["sku"]
            brand = data["brand"]["name"]
            price = data["offers"]["price"]
            stock = data["offers"]["availability"].split("/")[-1]
            if stock == "InStock":
                is_available = 1
            else:
                is_available = 2
            try:
                rating = data["aggregateRating"]["ratingValue"]
                no_of_rating = data["aggregateRating"]["ratingCount"]
            except:
                rating = ""
                no_of_rating = ""

            ProductCodeName = "SKU"
            ProductCodevalue = product_id

            item = ProductItem()

            item["title"] = title
            item["price"] = price
            item["was_price"] = mrp_price
            item["link"] = product_url
            item["image"] = img_url
            item["sku"] = product_id
            item["ProductCodeName"] = ProductCodeName
            item["ProductCodevalue"] = ProductCodevalue
            item["is_available"] = is_available
            item["brand"] = brand
            item["rating"] = rating
            item["product_rating"] = rating
            item["product_total_ratings"] = no_of_rating
            item["description"] = description
            item["ingredients"] = ""
            item["multiimages"] = image
            item["qty"] = ""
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
