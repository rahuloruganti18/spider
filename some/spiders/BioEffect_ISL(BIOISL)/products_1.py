import json
import re

from ..Base_handler.base_retailer import BaseRetailerSpider


class RetailerSpider(BaseRetailerSpider):

    name = "bioeffect_prod"

    site_id = 1293

    def __init__(self, check_database=1, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.existing_prod = int(check_database)

    # =========================================================
    # CATEGORY PRODUCT ELEMENTS
    # =========================================================

    def get_product_elements(self, response):

        product_element = response.xpath(
            "//ul[contains(@class, 'gridSection__grid')]/li[contains(@class, 'gridSection__item')]"
        )
        return product_element

    # ==================================================
    # PRODUCT URL EXTRACTION
    # ==================================================

    def get_product_url(self, response, product):
        url = product.xpath(".//a/@href").get()
        return url

    # =========================================================
    # PRODUCT COUNT
    # =========================================================

    def get_product_count(self, response):

        product_count = response.xpath(
            "//h2[contains(@class, 'gridSection__title')]/text()"
        ).re_first(r"(\d+)")

        return product_count

    # =========================================================
    # NEXT PAGE
    # =========================================================

    def get_next_page(self, response):

        next_page = response.xpath('//link[@rel="next"]/@href').get()
        return next_page

    # =========================================================
    # PRODUCT DETAILS
    # JSON-LD EXTRACTION
    # =========================================================

    def extract_product(self, response):

        title = product_url = product_id = description = brand = price = (
            is_available
        ) = ProductCodeName = ProductCodevalue = rating = ingredients = noof_rating = (
            None
        )

        product_url = response.url
        json_data = response.xpath(
            '//script[@type="application/ld+json"]/text()'
        ).getall()

        for script in json_data:
            try:
                data = json.loads(script)
                if data.get("@type") != "Product":
                    continue

                title = data.get("name")
                image = data.get("image")
                product_url = response.url
                product_id = data.get("gtin")
                if not product_id:
                    product_id = product_url.rstrip("/").split("/")[-1]
                description = response.xpath(
                    "//div[@role='tabpanel' and contains(@id,'-0')]//div[contains(@class,'vb2wrW_richText')]//text()"
                ).getall()

                description = " ".join(x.strip() for x in description if x.strip())
                if not description:
                    description = data.get("description")
                brand = data.get("brand", {}).get("name")

                offers = data.get("offers", {})
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}

                price = offers.get("price")
                availability = offers.get("availability", "")
                is_available = 1 if "InStock" in availability else 2

                rating_data = data.get("aggregateRating", {})
                rating = rating_data.get("ratingValue")
                # rating = round(rating, 2)
                noof_rating = rating_data.get("ratingCount")
                multiimages = response.xpath(
                    "//div[@class='sDO2UW_gallery__imageWrap']//picture/source[1]/@srcset"
                ).getall()

                multiimages = " | ".join(multiimages)

                ingredients = response.xpath(
                    "//div[@role='tabpanel' and contains(@id,'-1')]//div[contains(@class,'vb2wrW_richText')]//text()"
                ).getall()

                ingredients = " ".join(x.strip() for x in ingredients if x.strip())

                if not description or not description.strip():
                    description = f"{title} - {product_id}"

                ProductCodeName = "gtin"
                ProductCodevalue = product_id

                # print("TITLE:", title)
                # print("PRICE:", price)
                # print("URL:", product_url)
                # print("IMAGE:", image)
                # print("SKU:", product_id)
                # print("ProductCodeName:", ProductCodeName)
                # print("ProductCodevalue:", ProductCodevalue)
                # print("BRAND:", brand)
                # print("RATING:", rating)
                # print("TOTAL RATINGS:", noof_rating)
                # print("DESCRIPTION:", description)
                # print("IS_AVAILABLE:", is_available)
                # print("INGREDIENTS:", ingredients)
                # print("MULTI IMAGES:", multiimages)
                # print("-" * 80)
                # exit()

                return {
                    "title": title,
                    "price": price,
                    "link": product_url,
                    "image": image,
                    "sku": product_id,
                    "ProductCodeName": ProductCodeName,
                    "ProductCodevalue": ProductCodevalue,
                    "brand": brand,
                    "rating": rating,
                    "product_rating": rating,
                    "product_total_ratings": noof_rating,
                    "description": description,
                    "is_available": is_available,
                    "ingredients": ingredients,
                    "multiimages": multiimages,
                }
            except (json.JSONDecodeError, AttributeError, TypeError):
                continue

        return None

    # =========================================================
    # EXISTING PRODUCT EXTRACTION
    # =========================================================

    def extract_existing_product(self, response, product, url, sku):

        title = product.xpath(".//h3/text()").get()
        price = product.xpath(".//span[contains(@class,'price')]/text()").get()
        image = product.xpath(".//img/@src").get()
        if not product_url:
            product_url = url
        if not product_id:
            product_id = sku

        return {
            "title": title,
            "price": price,
            "link": product_url,
            "image": image,
            "sku": product_id,
        }
