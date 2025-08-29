# -*- coding: utf-8 -*-
import logging
import os
import threading
import traceback
from typing import Optional, Dict, Any

from funasr import AutoModel

# ===================== 配置管理优化 =====================
# 统一日志配置
logger = logging.getLogger(__name__)


class ASRConfig:
    """ASR配置管理类"""
    
    def __init__(self):
        # 设备配置
        self.device_type = os.getenv("DEVICE_TYPE", "cpu")
        self.cpu_num = self._safe_int_convert(os.getenv("ncpu", "4"), 4)
        
        # 语言和处理配置
        self.language = os.getenv("language", "zh")
        self.batch_size = self._safe_int_convert(os.getenv("batch_size", "64"), 64)
        self.use_itn = self._safe_bool_convert(os.getenv("use_itn", "False"))
        
        # 模型配置
        self.model = os.getenv(
            "model", 
            "iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch"
        )
        self.vad_model = os.getenv(
            "vad_model", 
            "iic/speech_fsmn_vad_zh-cn-16k-common-pytorch"
        )
        self.punc_model = os.getenv(
            "punc_model", 
            "iic/punc_ct-transformer_cn-en-common-vocab471067-large"
        )
        self.spk_model = os.getenv(
            "spk_model", 
            "iic/speech_campplus_sv_zh-cn_16k-common"
        )
        
        # 模型版本
        self.model_revision = os.getenv("model_revision", "v2.0.4")
        
        # 验证配置
        self.validate()
    
    def _safe_int_convert(self, value: str, default: int) -> int:
        """Safe integer conversion"""
        try:
            return int(value)
        except (ValueError, TypeError):
            logger.warning(f"Invalid integer value: {value}, using default: {default}")
            return default
    
    def _safe_bool_convert(self, value: str) -> bool:
        """Safe boolean conversion"""
        if isinstance(value, bool):
            return value
        return str(value).lower() in ('true', '1', 'yes', 'on')
    
    def validate(self):
        """Validate configuration"""
        if self.cpu_num <= 0:
            raise ValueError("cpu_num must be positive")
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")
        if self.device_type not in ['cpu', 'cuda', 'mps']:
            logger.warning(f"Unknown device_type: {self.device_type}, using cpu")
            self.device_type = 'cpu'
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format"""
        return {
            'device_type': self.device_type,
            'cpu_num': self.cpu_num,
            'language': self.language,
            'batch_size': self.batch_size,
            'use_itn': self.use_itn,
            'model': self.model,
            'vad_model': self.vad_model,
            'punc_model': self.punc_model,
            'spk_model': self.spk_model,
            'model_revision': self.model_revision
        }

# 创建全局配置实例
asr_config = ASRConfig()

class FunASR:
    """
    FunASR语音识别封装类
    
    功能:
    - 支持文本和 SRT 格式输出
    - 线程安全的模型初始化
    - 完善的错误处理
    """
    
    def __init__(self, config: Optional[ASRConfig] = None):
        self.__model: Optional[AutoModel] = None
        self.__config = config or asr_config
        self.__init_lock = threading.Lock()
        self.__is_initialized = False
        
        logger.info(f"FunASR initialized with config: {self.__config.to_dict()}")

    def init_model(self) -> bool:
        """
        Initialize model (thread-safe)
        
        Returns:
            bool: Whether initialization was successful
        """
        if self.__is_initialized and self.__model:
            return True
            
        with self.__init_lock:
            # Double-check
            if self.__is_initialized and self.__model:
                return True
                
            try:
                logger.info("funasr :: Starting model initialization...")
                
                self.__model = AutoModel(
                    model=self.__config.model,
                    model_revision=self.__config.model_revision,
                    vad_model=self.__config.vad_model,
                    vad_model_revision=self.__config.model_revision,
                    punc_model=self.__config.punc_model,
                    punc_model_revision=self.__config.model_revision,
                    spk_model=self.__config.spk_model,
                    log_level="error",
                    trust_remote_code=False,
                    disable_update=True,
                    device=self.__config.device_type,
                    ncpu=self.__config.cpu_num,
                    hub="ms",
                )
                
                self.__is_initialized = True
                logger.info("funasr :: Model initialization complete")
                return True
                
            except Exception as e:
                error_msg = f"funasr :: Model initialization failed: {str(e)}"
                logger.error(error_msg)
                logger.error(traceback.format_exc())
                self.__model = None
                self.__is_initialized = False
                raise RuntimeError(error_msg) from e
    
    def is_ready(self) -> bool:
        """Check if model is ready"""
        return self.__is_initialized and self.__model is not None
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get model information"""
        return {
            'is_initialized': self.__is_initialized,
            'config': self.__config.to_dict(),
            'model_loaded': self.__model is not None
        }

    def __convert_time_to_srt_format(self, time_in_milliseconds: int) -> str:
        """Convert milliseconds to SRT time format"""
        if time_in_milliseconds < 0:
            time_in_milliseconds = 0
            
        hours = time_in_milliseconds // 3600000
        time_in_milliseconds %= 3600000
        minutes = time_in_milliseconds // 60000
        time_in_milliseconds %= 60000
        seconds = time_in_milliseconds // 1000
        milliseconds = time_in_milliseconds % 1000

        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"

    def __text_to_srt(self, idx: int, speaker_id: str, msg: str, 
                     start_microseconds: int, end_microseconds: int) -> str:
        """Generate SRT subtitle entry"""
        try:
            start_time = self.__convert_time_to_srt_format(start_microseconds)
            end_time = self.__convert_time_to_srt_format(end_microseconds)
            
            # Clean text content
            cleaned_msg = str(msg).strip()
            if not cleaned_msg:
                cleaned_msg = "[Empty]"
            
            srt_entry = f"""{idx + 1}
{start_time} --> {end_time}
{cleaned_msg}
"""
            return srt_entry
            
        except Exception as e:
            logger.error(f"Failed to generate SRT entry: {str(e)}")
            return f"{idx + 1}\n00:00:00,000 --> 00:00:01,000\n[Error]\n"

    def transcribe(self, audio_file: str, output_type: str = "txt") -> str:
        """
        Perform speech recognition
        
        Args:
            audio_file: Audio file path
            output_type: Output type, 'txt' or 'srt'
            
        Returns:
            str: Recognition result text or SRT subtitles
            
        Raises:
            RuntimeError: Model not initialized or recognition failed
            ValueError: Parameter error
            FileNotFoundError: File not found
        """
        # Parameter validation
        if not audio_file:
            raise ValueError("Audio file path cannot be empty")
            
        if not os.path.exists(audio_file):
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
            
        if output_type not in ['txt', 'srt']:
            raise ValueError(f"Unsupported output type: {output_type}, only supports 'txt' or 'srt'")
        
        # Ensure model is initialized
        if not self.init_model():
            raise RuntimeError("Model initialization failed")
        
        try:
            logger.info(f"funasr :: Starting recognition for audio file: {audio_file}")
            
            # Execute recognition
            result = self.__model.generate(
                input=audio_file, 
                batch_size_s=300, 
                batch_size_token_threshold_s=40
            )
            
            if not result or len(result) == 0:
                raise RuntimeError("Recognition result is empty")
            
            # Extract text result
            text = result[0].get('text', '')
            if not text:
                logger.warning("Recognition result text is empty")
                text = "[No speech detected]"
            
            logger.info(f"funasr :: Recognition complete: {audio_file}")
            
            # Process result according to output type
            if output_type == "srt":
                return self.__generate_srt_output(result[0])
            else:
                return text
                
        except Exception as e:
            error_msg = f"funasr :: Recognition failed: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            raise RuntimeError(error_msg) from e
    
    def __generate_srt_output(self, result: Dict[str, Any]) -> str:
        """Generate SRT subtitle output"""
        try:
            sentences = result.get('sentence_info', [])
            if not sentences:
                logger.warning("No sentence information found, cannot generate SRT")
                return result.get('text', '[No speech detected]')
            
            subtitles = []
            for idx, sentence in enumerate(sentences):
                try:
                    sub = self.__text_to_srt(
                        idx,
                        sentence.get('spk', 'Speaker'),
                        sentence.get('text', ''),
                        sentence.get('start', 0),
                        sentence.get('end', 1000)
                    )
                    subtitles.append(sub)
                except Exception as e:
                    logger.error(f"Error processing sentence {idx}: {str(e)}")
                    continue
            
            if not subtitles:
                return result.get('text', '[No speech detected]')
                
            return "\n".join(subtitles)
            
        except Exception as e:
            logger.error(f"Failed to generate SRT output: {str(e)}")
            return result.get('text', '[No speech detected]')
    
    def cleanup(self):
        """Clean up resources"""
        try:
            if self.__model:
                # Call cleanup method if model has one
                if hasattr(self.__model, 'cleanup'):
                    self.__model.cleanup()
                self.__model = None
            
            self.__is_initialized = False
            logger.info("funasr :: Resource cleanup complete")
            
        except Exception as e:
            logger.error(f"funasr :: Resource cleanup failed: {str(e)}")
# ===================== Global Instance =====================
# Create global FunASR instance
funasr = FunASR()

# Register cleanup function
import atexit
@atexit.register
def cleanup_funasr():
    """Clean up FunASR resources on application shutdown"""
    logger.info("Cleaning up FunASR resources...")
    funasr.cleanup()
    logger.info("FunASR resource cleanup complete")
