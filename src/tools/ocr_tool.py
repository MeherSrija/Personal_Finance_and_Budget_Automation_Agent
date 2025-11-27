"""
Receipt OCR Tool - Extract transaction data from receipt images
"""
from pathlib import Path
from typing import Dict, Any, List
import re
from datetime import datetime
from tools.base import Tool, ToolMetadata, ToolCategory
from config import Config

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

try:
    from google.cloud import vision
    VISION_API_AVAILABLE = True
except ImportError:
    VISION_API_AVAILABLE = False


class ReceiptOCRTool(Tool):
    """Tool for extracting transaction data from receipt images using OCR"""
    
    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="receipt_ocr",
            description="Extract transaction data from receipt images using OCR",
            category=ToolCategory.INGESTION,
            parameters_schema={
                "required": ["image_path"],
                "properties": {
                    "image_path": {"type": "string", "description": "Path to receipt image"},
                    "use_vision_api": {"type": "boolean", "default": False},
                    "merchant_name": {"type": "string", "default": None}
                }
            },
            requires_credentials=True
        )
    
    def execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract transaction data from receipt image
        
        Returns:
            {
                "success": bool,
                "result": {
                    "transactions": List[Dict],
                    "merchant": str,
                    "total": float,
                    "date": str,
                    "raw_text": str
                }
            }
        """
        image_path = parameters["image_path"]
        use_vision_api = parameters.get("use_vision_api", Config.USE_VISION_API)
        merchant_name = parameters.get("merchant_name")
        
        # Check if image exists
        if not Path(image_path).exists():
            return {
                "success": False,
                "error": f"Image file not found: {image_path}"
            }
        
        # Extract text using OCR
        if use_vision_api and VISION_API_AVAILABLE:
            text = self._extract_with_vision_api(image_path)
        elif TESSERACT_AVAILABLE:
            text = self._extract_with_tesseract(image_path)
        else:
            return {
                "success": False,
                "error": "No OCR engine available. Install pytesseract or enable Google Vision API"
            }
        
        if not text:
            return {
                "success": False,
                "error": "Failed to extract text from image"
            }
        
        # Parse receipt data
        parsed = self._parse_receipt_text(text, merchant_name)
        
        return {
            "success": True,
            "result": parsed
        }
    
    def _extract_with_tesseract(self, image_path: str) -> str:
        """Extract text using Tesseract OCR"""
        try:
            image = Image.open(image_path)
            text = pytesseract.image_to_string(image)
            self.logger.info(f"Extracted {len(text)} characters with Tesseract")
            return text
        except Exception as e:
            self.logger.error(f"Tesseract extraction failed: {e}")
            return ""
    
    def _extract_with_vision_api(self, image_path: str) -> str:
        """Extract text using Google Vision API"""
        try:
            client = vision.ImageAnnotatorClient()
            
            with open(image_path, 'rb') as f:
                content = f.read()
            
            image = vision.Image(content=content)
            response = client.text_detection(image=image)
            texts = response.text_annotations
            
            if texts:
                text = texts[0].description
                self.logger.info(f"Extracted {len(text)} characters with Vision API")
                return text
            
            return ""
        except Exception as e:
            self.logger.error(f"Vision API extraction failed: {e}")
            return ""
    
    def _parse_receipt_text(self, text: str, merchant_hint: str = None) -> Dict[str, Any]:
        """Parse extracted text to find merchant, date, total, and items"""
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        # Try to find merchant (usually first few lines)
        merchant = merchant_hint or "Unknown Merchant"
        if not merchant_hint and lines:
            merchant = lines[0]
        
        # Try to find total amount
        total = 0.0
        total_patterns = [
            r'total[:\s]*\$?\s*(\d+\.\d{2})',
            r'amount[:\s]*\$?\s*(\d+\.\d{2})',
            r'balance[:\s]*\$?\s*(\d+\.\d{2})'
        ]
        
        for line in lines:
            for pattern in total_patterns:
                match = re.search(pattern, line.lower())
                if match:
                    total = float(match.group(1))
                    break
            if total > 0:
                break
        
        # Try to find date
        date = None
        date_patterns = [
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'(\d{4}[/-]\d{1,2}[/-]\d{1,2})',
        ]
        
        for line in lines:
            for pattern in date_patterns:
                match = re.search(pattern, line)
                if match:
                    try:
                        date_str = match.group(1)
                        # Try to parse
                        for fmt in ['%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d', '%m-%d-%Y']:
                            try:
                                date = datetime.strptime(date_str, fmt).date().isoformat()
                                break
                            except:
                                continue
                    except:
                        pass
            if date:
                break
        
        # If no date found, use today
        if not date:
            date = datetime.now().date().isoformat()
        
        # Create transaction
        transaction = {
            "date": date,
            "description": f"{merchant} - Receipt",
            "amount": total,
            "merchant": merchant,
            "source": "ocr"
        }
        
        return {
            "transactions": [transaction] if total > 0 else [],
            "merchant": merchant,
            "total": total,
            "date": date,
            "raw_text": text
        }

