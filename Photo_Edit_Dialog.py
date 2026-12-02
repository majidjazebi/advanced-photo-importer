# -*- coding: utf-8 -*-
# Copyright (C) 2026 Majid Jazebi
# Web: Geotechzone.com
# All rights reserved.
# This plugin is licensed under GNU GPL v3.
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDialog, 
    QVBoxLayout, 
    QHBoxLayout, 
    QLabel, 
    QLineEdit, 
    QPushButton, 
    QGroupBox, 
    QGridLayout, 
    QDialogButtonBox,
    QMessageBox
)
from qgis.PyQt.QtGui import QPixmap, QImage, QDesktopServices 
from qgis.PyQt.QtCore import Qt, pyqtSignal, QUrl, QCoreApplication
import os
from .qt_compat import AlignCenter, KeepAspectRatio, SmoothTransformation, Checked, ButtonOk, ButtonCancel

from qgis.core import (
    QgsPointXY,
    QgsCoordinateTransform,
    QgsCoordinateReferenceSystem,
    QgsProject,
    QgsMessageLog,
    Qgis,
)

class PhotoEditDialog(QDialog):

    # Define the signal to send updated metadata back to the main plugin
    metadata_updated = pyqtSignal(int, float, float, float) # feat_id, lon, lat, direction
    visibility_changed = pyqtSignal(int, bool) # feat_id, is_visible
    label_text_updated = pyqtSignal(int, str) # feat_id, label_text
    photo_time_updated = pyqtSignal(int, str) # feat_id, photo_time

    def __init__(self, parent=None, iface=None, layer=None):
        super(PhotoEditDialog, self).__init__(parent)
        
        self.iface = iface
        self.layer = layer
        self.current_feat_id = -1
        self.current_photo_path = ""
        self.current_index = -1
        self.photo_list = []
        self.include_hidden = False
        self.current_feat_id = -1
        self.current_photo_path = ""
        self.current_index = -1
        self.photo_list = []
        self.setWindowTitle(self.tr("Edit Photo Metadata"))
        
        # --- UI ELEMENTS ---
        
        self.photo_label = QLabel(self.tr("Photo Preview"))
        self.photo_label.setAlignment(AlignCenter)
        self.photo_label.setFixedSize(300, 200) # Fixed size for preview
        self.photo_label.setStyleSheet("border: 1px solid gray;")
        
        # Navigation bar (Prev / Next)
        self.nav_layout = QHBoxLayout()
        self.btn_prev = QPushButton(self.tr("◀ Prev"))
        self.btn_prev.setToolTip(self.tr("Show previous photo"))
        self.btn_prev.clicked.connect(self.show_prev_photo)
        self.btn_prev.setEnabled(False)
        
        self.lbl_photo_index = QLabel("0 / 0")
        self.lbl_photo_index.setAlignment(AlignCenter)
        self.lbl_photo_index.setStyleSheet("font-weight: bold; color: #2d3e50;")
        
        self.btn_next = QPushButton(self.tr("Next ▶"))
        self.btn_next.setToolTip(self.tr("Show next photo"))
        self.btn_next.clicked.connect(self.show_next_photo)
        self.btn_next.setEnabled(False)
        
        self.nav_layout.addWidget(self.btn_prev)
        self.nav_layout.addWidget(self.lbl_photo_index)
        self.nav_layout.addWidget(self.btn_next)
        
        # Option to include hidden photos in navigation
        self.chk_include_hidden = QCheckBox(self.tr("Include hidden photos"))
        self.chk_include_hidden.setToolTip(self.tr("When checked, Prev/Next will also cycle through hidden (invisible) photos"))
        self.chk_include_hidden.setChecked(False)
        self.chk_include_hidden.stateChanged.connect(self._on_include_hidden_changed)
        self.nav_layout.addWidget(self.chk_include_hidden)
        
        self.nav_layout.addStretch()
        
        # Metadata fields
        self.line_lon = QLineEdit()
        self.line_lat = QLineEdit()
        self.line_dir = QLineEdit()
        self.line_photo_time = QLineEdit()  # NEW: Photo time field
        self.line_photo_time.setPlaceholderText(self.tr("YYYY:MM:DD HH:MM:SS"))
        
        # Label text field
        self.line_label = QLineEdit()
        self.line_label.setPlaceholderText(self.tr("Label text (shown on map)"))
        
        # Visibility checkbox
        self.chk_visible = QCheckBox(self.tr("Visible"))
        self.chk_visible.setChecked(True)  # Default to visible
        self.chk_visible.stateChanged.connect(self._on_visibility_changed)
        
        # NEW: Button to open the high-quality original photo
        self.btn_open_original = QPushButton(self.tr("See High quality Photo"))
        self.btn_open_original.clicked.connect(self.open_original_photo)
        
        # Button Box (OK/Cancel)
        self.buttonBox = QDialogButtonBox(ButtonOk | ButtonCancel)
        
        # Rename the 'Ok' button to 'Update' for clarity in this context
        self.update_button = self.buttonBox.button(ButtonOk)
        self.update_button.setText(self.tr("Update"))
        
        # Connect signals
        # IMPORTANT: Connect to self.update_and_stay_open instead of self.accept or self.done
        self.buttonBox.accepted.connect(self.update_and_stay_open) 
        self.buttonBox.rejected.connect(self.reject)
        
        # --- LAYOUT ---
        
        # Group Box for Metadata
        meta_group = QGroupBox(self.tr("Coordinates & Direction"))
        meta_layout = QGridLayout()
        meta_layout.addWidget(QLabel(self.tr("Longitude:")), 0, 0)
        meta_layout.addWidget(self.line_lon, 0, 1)
        meta_layout.addWidget(QLabel(self.tr("Latitude:")), 1, 0)
        meta_layout.addWidget(self.line_lat, 1, 1)
        meta_layout.addWidget(QLabel(self.tr("Direction (0-360°):")), 2, 0)
        meta_layout.addWidget(self.line_dir, 2, 1)
        meta_layout.addWidget(QLabel(self.tr("Photo Time:")), 3, 0)
        meta_layout.addWidget(self.line_photo_time, 3, 1)
        meta_layout.addWidget(QLabel(self.tr("Label:")), 4, 0)
        meta_layout.addWidget(self.line_label, 4, 1)
        meta_layout.addWidget(self.chk_visible, 5, 0, 1, 2)  # Span 2 columns
        meta_group.setLayout(meta_layout)
        
        # Main Layout
        main_layout = QVBoxLayout(self)
        main_layout.addWidget(self.photo_label)
        main_layout.addLayout(self.nav_layout)
        main_layout.addWidget(self.btn_open_original) # NEW BUTTON
        main_layout.addWidget(meta_group)
        main_layout.addWidget(self.buttonBox)
        
        self.setLayout(main_layout)

    def tr(self, message):
        """Get the translation for a string using Qt translation API."""
        return QCoreApplication.translate('PhotoEditDialog', message)

    def set_context(self, iface, layer):
        """Set the QGIS interface and photo layer for navigation and map recentering."""
        self.iface = iface
        self.layer = layer

    def _build_photo_list(self):
        """Build the internal list of photo features from the current layer.
        If include_hidden is False, only visible photos are included."""
        self.photo_list = []
        if not self.layer or not self.layer.isValid():
            return

        fields = self.layer.fields()
        path_idx = fields.indexOf('path')
        lon_idx = fields.indexOf('longitude')
        lat_idx = fields.indexOf('latitude')
        dir_idx = fields.indexOf('direction')
        vis_idx = fields.indexOf('visible')
        lbl_idx = fields.indexOf('label_text')
        time_idx = fields.indexOf('photo_time')

        for feature in self.layer.getFeatures():
            is_visible = feature.attribute(vis_idx) if vis_idx >= 0 else True
            if not self.include_hidden and not is_visible:
                continue
            self.photo_list.append({
                'feat_id': feature.id(),
                'path': feature.attribute(path_idx) if path_idx >= 0 else '',
                'lon': feature.attribute(lon_idx) if lon_idx >= 0 else None,
                'lat': feature.attribute(lat_idx) if lat_idx >= 0 else None,
                'direction': feature.attribute(dir_idx) if dir_idx >= 0 else None,
                'is_visible': is_visible,
                'label_text': feature.attribute(lbl_idx) if lbl_idx >= 0 else '',
                'photo_time': feature.attribute(time_idx) if time_idx >= 0 else '',
            })

    def _on_include_hidden_changed(self, state):
        """Handle the 'Include hidden photos' checkbox change."""
        from qgis.core import QgsMessageLog, Qgis
        self.include_hidden = state == Checked
        # Rebuild the list and keep the current photo if still visible in the filtered list
        current_feat_id = self.current_feat_id
        self._build_photo_list()
        # Try to locate the current photo in the new list
        self.current_index = -1
        if current_feat_id != -1:
            for i, p in enumerate(self.photo_list):
                if p['feat_id'] == current_feat_id:
                    self.current_index = i
                    break
        self._update_nav_state()
        QgsMessageLog.logMessage(
            f"[NAV] Include hidden photos: {self.include_hidden}, {len(self.photo_list)} photos in list",
            'Photo Plugin', Qgis.Info
        )

    def _update_nav_state(self):
        """Update the Prev/Next button states and index label."""
        count = len(self.photo_list)
        if count == 0:
            self.lbl_photo_index.setText("0 / 0")
            self.btn_prev.setEnabled(False)
            self.btn_next.setEnabled(False)
        else:
            self.lbl_photo_index.setText(f"{self.current_index + 1} / {count}")
            self.btn_prev.setEnabled(self.current_index > 0)
            self.btn_next.setEnabled(self.current_index < count - 1)

    def _select_and_zoom_to_feature(self, feat_id, lon, lat):
        """Recenter the map canvas on the feature coordinates."""
        if not self.layer or not self.iface:
            return

        # Recenter the map canvas on the feature coordinates
        if lon is not None and lat is not None:
            try:
                point = QgsPointXY(lon, lat)
                canvas = self.iface.mapCanvas()
                canvas_crs = canvas.mapSettings().destinationCrs()
                layer_crs = self.layer.crs()
                if layer_crs.authid() != canvas_crs.authid():
                    transform = QgsCoordinateTransform(layer_crs, canvas_crs, QgsProject.instance())
                    point = transform.transform(point)
                canvas.setCenter(point)
                canvas.refresh()
            except Exception as e:
                QgsMessageLog.logMessage(
                    f"[NAV] Failed to recenter map: {e}",
                    'Photo Plugin', Qgis.Warning
                )

    def show_prev_photo(self):
        """Display the previous photo in the list."""
        if self.current_index > 0:
            self.current_index -= 1
            self._display_photo_at_index(self.current_index)

    def show_next_photo(self):
        """Display the next photo in the list."""
        if self.current_index < len(self.photo_list) - 1:
            self.current_index += 1
            self._display_photo_at_index(self.current_index)

    def _display_photo_at_index(self, index):
        """Display the photo at the given list index and highlight it on the map."""
        if index < 0 or index >= len(self.photo_list):
            return

        p = self.photo_list[index]
        self.current_feat_id = p['feat_id']
        self.current_photo_path = p['path']

        self.display_photo_and_metadata(
            p['feat_id'],
            p['path'],
            p['lon'],
            p['lat'],
            p['direction'],
            p['is_visible'],
            p['label_text'],
            p['photo_time'],
        )
        self._update_nav_state()
        self._select_and_zoom_to_feature(p['feat_id'], p['lon'], p['lat'])

    def display_photo_and_metadata(self, feat_id, path, lon, lat, direction, is_visible=True, label_text='', photo_time=''):
        """Loads and displays the photo preview and metadata."""
        # Rebuild the photo list from the current layer and locate this feature
        self._build_photo_list()
        self.current_index = -1
        for i, p in enumerate(self.photo_list):
            if p['feat_id'] == feat_id:
                self.current_index = i
                break

        self.current_feat_id = feat_id
        self.current_photo_path = path
        
        # Set Metadata
        self.line_lon.setText(str(lon))
        self.line_lat.setText(str(lat))
        self.line_dir.setText(str(direction))
        self.line_photo_time.setText(str(photo_time) if photo_time else '')  # NEW
        self.chk_visible.setChecked(is_visible)
        self.line_label.setText(label_text if label_text else os.path.basename(path))
        
        # Load Photo Preview
        if os.path.exists(path):
            try:
                pixmap = QPixmap(path)
                if not pixmap.isNull():
                    # Scale the pixmap to fit the label size while maintaining aspect ratio
                    scaled_pixmap = pixmap.scaled(self.photo_label.size(), 
                                                  KeepAspectRatio, 
                                                  SmoothTransformation)
                    self.photo_label.setPixmap(scaled_pixmap)
                    self.photo_label.setText("") # Clear "Photo Preview" text
                else:
                    self.photo_label.setText(self.tr("Could not load image file."))
            except Exception as e:
                self.photo_label.setText(self.tr(f"Error loading image: {e}"))
        else:
            self.photo_label.setText(self.tr("File not found."))
        
        self._update_nav_state()
        self._select_and_zoom_to_feature(feat_id, lon, lat)
            
    def open_original_photo(self):
        """
        Opens the high-quality original photo file using the system's default 
        image viewer/browser.
        """
        if self.current_photo_path and os.path.exists(self.current_photo_path):
            try:
                # Use QDesktopServices to open the file with the default application
                QDesktopServices.openUrl(QUrl.fromLocalFile(self.current_photo_path))
            except Exception as e:
                # Handle cases where the default application fails to launch
                QMessageBox.critical(self, self.tr("Open Error"), self.tr(f"Failed to open photo: {e}"))
        else:
            QMessageBox.warning(self, self.tr("Open Error"), self.tr("Photo file path is invalid or empty."))

    def update_and_stay_open(self):
        """
        Handles the 'Update' button click: emits the signal but keeps the 
        dialog open for further edits.
        """
        try:
            # 1. Validate and Parse Input
            new_lon = float(self.line_lon.text())
            new_lat = float(self.line_lat.text())
            new_direction = float(self.line_dir.text())

            # 2. Emit Signal to Main Plugin
            if self.current_feat_id != -1:
                self.metadata_updated.emit(
                    self.current_feat_id, 
                    new_lon, 
                    new_lat, 
                    new_direction
                )
                # Also emit label text update
                new_label = self.line_label.text()
                
                # Emit photo time update
                new_photo_time = self.line_photo_time.text()
                self.photo_time_updated.emit(self.current_feat_id, new_photo_time)
                self.label_text_updated.emit(self.current_feat_id, new_label)
            
            # NOTE: DO NOT CALL self.accept() or self.close()
            # The dialog stays open as requested.

        except ValueError:
            QMessageBox.critical(self, self.tr("Input Error"), self.tr("Please enter valid numerical values for Longitude, Latitude, and Direction."))
        except Exception as e:
            QMessageBox.critical(self, self.tr("Update Error"), self.tr(f"An unexpected error occurred: {e}"))
            
    def _on_visibility_changed(self, state):
        """Handle visibility checkbox state changes."""
        if self.current_feat_id != -1:
            is_visible = state == Checked
            self.visibility_changed.emit(self.current_feat_id, is_visible)
    
    def update_visibility_checkbox(self, feat_id, is_visible):
        """
        Updates the visibility checkbox state without triggering the signal.
        Used to sync the checkbox when visibility changes from external sources.
        """
        if self.current_feat_id == feat_id:
            # Block signals to prevent recursive updates
            self.chk_visible.blockSignals(True)
            self.chk_visible.setChecked(is_visible)
            self.chk_visible.blockSignals(False)
            
    def reject(self):
        """Overrides reject to close the window gracefully."""
        super(PhotoEditDialog, self).reject()