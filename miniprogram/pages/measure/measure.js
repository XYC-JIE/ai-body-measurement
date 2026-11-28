// pages/measure/measure.js
const {
  request,
  BASE_URL
} = require('../../utils/request.js');
const { canMeasure } = require('../../utils/quality-state.js');

const CONFIDENCE_LABELS = { high: '高', medium: '中', low: '低' };

Page({
  data: {
    height: '',
    frontImage: '',
    sideImage: '',
    frontImageUrl: "",
    sideImageUrl: "",
    frontStatus: '',
    frontLevel: '',
    frontMessage: '',
    frontConfidenceLabel: '',
    sideStatus: '',
    sideLevel: '',
    sideMessage: '',
    sideConfidenceLabel: '',
    checking: false,
    override: false,
    showOverride: false,
    issueHint: '',
    canMeasure: false,
    showGuide: false,
    showCamera: false,
    currentPhotoType: 'front',
    hasCameraAuth: false,
    measuring: false,
    guideSteps: [{
        title: '拍摄要求',
        content: '请穿着贴身衣物，站立姿势自然，背景简单纯色'
      },
      {
        title: '正面照片',
        content: '请确保全身在画面中，双臂自然下垂'
      },
      {
        title: '侧面照片',
        content: '请侧身站立，保持自然姿势，确保全身在画面中'
      }
    ]
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 0 });
    }
  },

  onLoad() {
    this.checkStoredData();
    this.checkCameraPermission();
  },

  // 检查摄像头权限
  checkCameraPermission() {
    const that = this;
    wx.getSetting({
      success(res) {
        if (res.authSetting['scope.camera']) {
          that.setData({
            hasCameraAuth: true
          });
        } else {
          that.requestCameraAuth();
        }
      },
      fail(err) {
        console.error('检查权限设置失败', err);
      }
    });
  },

  requestCameraAuth() {
    const that = this;
    wx.authorize({
      scope: 'scope.camera',
      success() {
        that.setData({
          hasCameraAuth: true
        });
        console.log('摄像头授权成功');
      },
      fail(err) {
        console.error('摄像头授权失败', err);
        that.showAuthGuide();
      }
    });
  },

  showAuthGuide() {
    wx.showModal({
      title: '需要摄像头权限',
      content: '身体测量需要使用摄像头拍摄正面和侧面照片，请授权摄像头权限',
      confirmText: '去设置',
      success(res) {
        if (res.confirm) {
          wx.openSetting({
            success(settingRes) {
              if (settingRes.authSetting['scope.camera']) {
                console.log('用户已在设置中授权摄像头权限');
              }
            }
          });
        }
      }
    });
  },

  openCamera(type) {
    if (!this.data.hasCameraAuth) {
      this.showAuthGuide();
      return;
    }

    this.setData({
      currentPhotoType: type,
      showCamera: true
    });
  },

  onHeightInput(e) {
    this.setData({
      height: e.detail.value
    }, () => this.refreshMeasureState());
  },

  onImageSelect(e) {
    const { type } = e.currentTarget.dataset;
    const that = this;

    wx.showActionSheet({
      itemList: ['拍摄', '从相册选择'],
      success(res) {
        if (res.tapIndex === 0) {
          that.openCamera(type);
        } else {
          that.chooseImage(type, ['album']);
        }
      },
      fail(res) {
        console.log('选择失败', res.errMsg);
      }
    });
  },

  closeCamera() {
    this.setData({
      showCamera: false
    });
  },

  takePhoto() {
    const ctx = wx.createCameraContext();
    const { currentPhotoType } = this.data;

    ctx.takePhoto({
      quality: 'high',
      success: (res) => {
        this.setPhoto(currentPhotoType, res.tempImagePath);
        this.closeCamera();
      },
      fail: (error) => {
        console.error('拍照失败', error);
        wx.showToast({
          title: '拍照失败',
          icon: 'none'
        });
      }
    });
  },

  cameraError(e) {
    console.error('相机错误:', e.detail);
    wx.showToast({
      title: '相机启动失败',
      icon: 'none'
    });
    this.closeCamera();
  },

  chooseImage(type, sourceType) {
    const that = this;
    wx.chooseImage({
      count: 1,
      sizeType: ['compressed'],
      sourceType: sourceType,
      success(res) {
        that.setPhoto(type, res.tempFilePaths[0]);
      },
      fail(error) {
        console.error('选择图片失败', error);
        wx.showToast({
          title: '选择图片失败',
          icon: 'none'
        });
      }
    });
  },

  setPhoto(type, path) {
    const patch = { override: false };
    if (type === 'front') {
      patch.frontImage = path;
    } else {
      patch.sideImage = path;
    }
    this.setData(patch, () => this.checkPhoto(type, path));
  },

  // 选图后立即上传并质检，返回的 url 供测量复用
  checkPhoto(type, filePath) {
    const that = this;
    this.checkSeq = this.checkSeq || { front: 0, side: 0 };
    const seq = ++this.checkSeq[type];
    const patch = {
      override: false
    };
    patch[`${type}Status`] = 'checking';
    patch[`${type}Level`] = '';
    patch[`${type}Message`] = '正在检查照片…';
    patch[`${type}ConfidenceLabel`] = '';
    patch[`${type}ImageUrl`] = '';

    this.setData(patch, () => this.refreshMeasureState());

    return new Promise((resolve) => {
      wx.uploadFile({
        url: `${BASE_URL}/upload/check`,
        filePath,
        name: 'file',
        formData: { view: type },
        header: {
          'Authorization': `Bearer ${wx.getStorageSync('token')}`
        },
        success: (res) => {
          if (seq !== that.checkSeq[type]) {
            resolve();
            return;
          }
          let data = {};
          try {
            data = JSON.parse(res.data);
          } catch (e) {
            data = {};
          }
          if (res.statusCode >= 200 && res.statusCode < 300 && data.level) {
            that.applyQuality(type, data);
          } else {
            that.markUnchecked(type, data.detail || '未能检查，可继续或重试');
          }
          resolve();
        },
        fail: () => {
          if (seq !== that.checkSeq[type]) {
            resolve();
            return;
          }
          that.markUnchecked(type, '网络异常，未能检查，可继续');
          resolve();
        }
      });
    });
  },

  applyQuality(type, result) {
    const patch = {};
    patch[`${type}Status`] = result.level;
    patch[`${type}Level`] = result.level;
    patch[`${type}Message`] = result.message;
    patch[`${type}ConfidenceLabel`] = CONFIDENCE_LABELS[result.confidence] || '';
    patch[`${type}ImageUrl`] = result.url || '';
    this.setData(patch, () => this.refreshMeasureState());
  },

  markUnchecked(type, message) {
    const patch = {};
    patch[`${type}Status`] = 'unchecked';
    patch[`${type}Level`] = 'unchecked';
    patch[`${type}Message`] = message || '未能检查，可继续或重试';
    patch[`${type}ConfidenceLabel`] = '';
    this.setData(patch, () => this.refreshMeasureState());
  },

  refreshMeasureState() {
    const { height, frontLevel, sideLevel, frontStatus, sideStatus, measuring, override } = this.data;
    const checking = frontStatus === 'checking' || sideStatus === 'checking';
    const blocked = frontLevel === 'fail' || sideLevel === 'fail';
    const showOverride = blocked && !override;

    let issueHint = '';
    if (blocked && !override) {
      issueHint = '照片未通过，继续测量可能导致围度偏差';
    } else if (override) {
      issueHint = '已选择继续，结果仅供参考';
    } else if (frontLevel === 'warn' || sideLevel === 'warn') {
      issueHint = '照片可优化，测量结果仅供参考';
    }

    this.setData({
      checking,
      showOverride,
      issueHint,
      canMeasure: canMeasure({
        height,
        frontLevel,
        sideLevel,
        checking,
        measuring,
        override
      })
    });
  },

  onContinueAnyway() {
    wx.showModal({
      title: '照片未通过',
      content: '继续测量可能导致围度偏差，确定继续吗？',
      confirmText: '继续测量',
      success: (res) => {
        if (res.confirm) {
          this.setData({ override: true }, () => this.refreshMeasureState());
        }
      }
    });
  },

  toggleGuide() {
    this.setData({
      showGuide: !this.data.showGuide
    });
  },

  uploadFile(tempImage) {
    return new Promise((resolve, reject) => {
      wx.uploadFile({
        url: `${BASE_URL}/upload/upload`,
        filePath: tempImage,
        name: 'file',
        header: {
          'Authorization': `Bearer ${wx.getStorageSync('token')}`
        },
        success: (res) => {
          let data = JSON.parse(res.data);
          if (data.url) {
            resolve(data.url);
          } else {
            reject(new Error('上传失败'));
          }
        },
        fail: (error) => {
          reject(error);
        }
      });
    });
  },

  clearData() {
    this.setData({
      height: '',
      frontImage: '',
      sideImage: '',
      frontImageUrl: "",
      sideImageUrl: "",
      frontStatus: '',
      frontLevel: '',
      frontMessage: '',
      frontConfidenceLabel: '',
      sideStatus: '',
      sideLevel: '',
      sideMessage: '',
      sideConfidenceLabel: '',
      checking: false,
      override: false,
      showOverride: false,
      issueHint: '',
      canMeasure: false
    });

    wx.removeStorageSync('measurementData');
  },

  checkStoredData() {
    const data = wx.getStorageSync('measurementData');
    if (!data) {
      return;
    }
    this.setData({
      height: data.height || '',
      frontImage: data.frontImage || '',
      sideImage: data.sideImage || ''
    }, () => {
      if (this.data.frontImage) {
        this.checkPhoto('front', this.data.frontImage);
      }
      if (this.data.sideImage) {
        this.checkPhoto('side', this.data.sideImage);
      }
      this.refreshMeasureState();
    });
  },

  saveToLocalStorage() {
    const data = {
      height: this.data.height,
      frontImage: this.data.frontImage,
      sideImage: this.data.sideImage
    };

    wx.setStorageSync('measurementData', data);
  },

  async handleMeasure() {
    if (!this.data.canMeasure) {
      wx.showToast({
        title: '请先完成照片检查',
        icon: 'none'
      });
      return;
    }

    try {
      let userId = wx.getStorageSync("userId");
      if (!userId) {
        wx.showToast({
          title: '请先登录',
          icon: 'none'
        });
        setTimeout(() => {
          wx.switchTab({
            url: '/pages/user/user',
          });
        }, 2000);
        return;
      }

      if (!this.data.height || !this.data.frontImage || !this.data.sideImage) {
        wx.showToast({
          title: '请填写完整信息',
          icon: 'none'
        });
        return;
      }

      this.setData({
        measuring: true
      }, () => this.refreshMeasureState());

      let frontImageUrl = this.data.frontImageUrl;
      let sideImageUrl = this.data.sideImageUrl;

      if (!frontImageUrl) {
        frontImageUrl = await this.uploadFile(this.data.frontImage);
      }
      if (!sideImageUrl) {
        sideImageUrl = await this.uploadFile(this.data.sideImage);
      }
      this.setData({
        frontImageUrl: frontImageUrl,
        sideImageUrl: sideImageUrl,
      });

      const res = await request('/measurement/', {
        method: 'POST',
        data: {
          height: parseFloat(this.data.height),
          front_image_url: frontImageUrl,
          side_image_url: sideImageUrl,
          details: []
        },
        header: {
          'Authorization': `Bearer ${wx.getStorageSync('token')}`
        },
      });

      wx.showToast({
        title: '测量成功',
        icon: 'success',
        duration: 1500
      });

      this.clearData();

      setTimeout(() => {
        wx.switchTab({
          url: `/pages/result/result`
        });
      }, 1500);
    } catch (error) {
      console.error('测量失败', error);
      wx.showToast({
        title: '测量失败',
        icon: 'none'
      });
    } finally {
      this.setData({
        measuring: false
      }, () => this.refreshMeasureState());
    }
  }
});
