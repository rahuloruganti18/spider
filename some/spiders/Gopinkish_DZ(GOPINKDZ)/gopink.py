import json
import re

from ..Base_handler.base_retailer import BaseRetailerSpider


class RetailerSpider(BaseRetailerSpider):

    name = "gopink_prod1"

    site_id = 1229

    # =========================================================
    # CATEGORY PRODUCT ELEMENTS
    # =========================================================

    def get_product_elements(self, response):

        product_element = response.xpath(
            '//ul[contains(@class, "products")]'
            '/li[contains(@class, "product-warp-item")]'
        )
        return product_element

    # =========================================================
    # PRODUCT COUNT
    # =========================================================

    def get_product_count(self, response):

        product_count = response.xpath(
            '//p[contains(@class, "woocommerce-result-count")]/text()'
        ).get()

        product_count = (
            re.search(r"\d+", product_count).group() if product_count else None
        )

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

        title = None
        product_url = response.url
        image = None
        product_id = None
        description = None
        brand = None
        offers = {}
        price = None
        availability = ""
        is_available = 2
        ProductCodeName = None
        ProductCodevalue = None
        rating = None
        noof_rating = None

        json_data = response.xpath(
            '//script[@type="application/ld+json"]/text()'
        ).getall()

        for script in json_data:

            try:
                product_data = json.loads(script)

            except json.JSONDecodeError:
                continue

            graph_data = product_data.get("@graph", [])

            for data in graph_data:

                if data.get("@type") != "Product":
                    continue

                title = data.get("name")
                description = data.get("description")

                brand_data = data.get("brand", {})

                brand = (
                    brand_data.get("name")
                    if isinstance(brand_data, dict)
                    else brand_data
                )

                product_id = data.get("sku")

                product_url = data.get("offers", {}).get("url") or response.url

                offers = data.get("offers", {})

                price = offers.get("price")

                availability = offers.get("availability", "")

                is_available = 1 if "InStock" in availability else 2

                images = data.get("image", [])

                if isinstance(images, str):
                    images = [images]

                multiimages = []

                for img in images:

                    if isinstance(img, dict) and img.get("url"):
                        multiimages.append(img.get("url"))

                    elif isinstance(img, str):
                        multiimages.append(img)

                image = multiimages[0] if multiimages else None

                multiimages = " | ".join(multiimages)

                aggregateRating = data.get("aggregateRating", {})

                rating = aggregateRating.get("ratingValue")

                noof_rating = aggregateRating.get("ratingCount")

                ProductCodeName = "GTIN"

                ProductCodevalue = data.get("gtin")

                if not description or not description.strip():

                    description = f"{title} - {product_id}"

                print("TITLE:", title)
                print("PRICE:", price)
                print("URL:", product_url)
                print("IMAGE:", image)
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
                    "multiimages": multiimages,
                }

        return None

    # =========================================================
    # EXISTING PRODUCT EXTRACTION
    # =========================================================

    def extract_existing_product(self, response, product, url, sku):

        title = (
            product.xpath(
                './/h2[contains(@class, "woocommerce-loop-product__title")]/text()'
            )
            .get(default="")
            .strip()
        )

        price = (
            product.xpath(
                './/span[contains(@class, "woocommerce-Price-amount")]//bdi/text()'
            )
            .get(default="")
            .strip()
        )

        product_url = product.xpath(
            './/a[contains(@class, "woocommerce-loop-product__link")]/@href'
        ).get()

        product_url = response.urljoin(product_url) if product_url else url

        product_id = (
            product.xpath(
                './/a[contains(@class, "add_to_cart_button")]/@data-product_sku'
            )
            .get(default="")
            .strip()
        )

        if not product_id:
            product_id = sku

        image = product.xpath('.//img[contains(@class, "wp-post-image")]/@src').get()

        if image:
            image = image.replace("-300x300", "")

        was_price = None

        return {
            "title": title,
            "price": price,
            "link": product_url,
            "image": image,
            "sku": product_id,
        }
