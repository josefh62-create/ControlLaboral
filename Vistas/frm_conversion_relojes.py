# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'frm_conversion_relojes.ui'
##
## Created by: Qt User Interface Compiler version 6.11.2
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QFrame,
    QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QScrollArea, QSizePolicy, QSpacerItem,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

class Ui_frmConversionRelojes(object):
    def setupUi(self, frmConversionRelojes):
        if not frmConversionRelojes.objectName():
            frmConversionRelojes.setObjectName(u"frmConversionRelojes")
        self.layoutRaiz = QVBoxLayout(frmConversionRelojes)
        self.layoutRaiz.setObjectName(u"layoutRaiz")
        self.layoutRaiz.setContentsMargins(0, 0, 0, 0)
        self.qscrContenido = QScrollArea(frmConversionRelojes)
        self.qscrContenido.setObjectName(u"qscrContenido")
        self.qscrContenido.setFrameShape(QFrame.NoFrame)
        self.qscrContenido.setWidgetResizable(True)
        self.qwdContenido = QWidget()
        self.qwdContenido.setObjectName(u"qwdContenido")
        self.layoutPagina = QVBoxLayout(self.qwdContenido)
        self.layoutPagina.setSpacing(10)
        self.layoutPagina.setObjectName(u"layoutPagina")
        self.layoutPagina.setContentsMargins(0, 0, 8, 0)
        self.qfrmEncabezado = QFrame(self.qwdContenido)
        self.qfrmEncabezado.setObjectName(u"qfrmEncabezado")
        self.layoutEncabezado = QVBoxLayout(self.qfrmEncabezado)
        self.layoutEncabezado.setSpacing(2)
        self.layoutEncabezado.setObjectName(u"layoutEncabezado")
        self.layoutEncabezado.setContentsMargins(0, 0, 0, 0)
        self.qlblTituloPagina = QLabel(self.qfrmEncabezado)
        self.qlblTituloPagina.setObjectName(u"qlblTituloPagina")

        self.layoutEncabezado.addWidget(self.qlblTituloPagina)

        self.qlblAyudaPagina = QLabel(self.qfrmEncabezado)
        self.qlblAyudaPagina.setObjectName(u"qlblAyudaPagina")

        self.layoutEncabezado.addWidget(self.qlblAyudaPagina)


        self.layoutPagina.addWidget(self.qfrmEncabezado)

        self.grpArchivos = QGroupBox(self.qwdContenido)
        self.grpArchivos.setObjectName(u"grpArchivos")
        self.layoutArchivos = QVBoxLayout(self.grpArchivos)
        self.layoutArchivos.setSpacing(8)
        self.layoutArchivos.setObjectName(u"layoutArchivos")
        self.qfrmAccionesArchivos = QFrame(self.grpArchivos)
        self.qfrmAccionesArchivos.setObjectName(u"qfrmAccionesArchivos")
        self.layoutAccionesArchivos = QHBoxLayout(self.qfrmAccionesArchivos)
        self.layoutAccionesArchivos.setSpacing(8)
        self.layoutAccionesArchivos.setObjectName(u"layoutAccionesArchivos")
        self.layoutAccionesArchivos.setContentsMargins(0, 0, 0, 0)
        self.qbtnAgregar = QPushButton(self.qfrmAccionesArchivos)
        self.qbtnAgregar.setObjectName(u"qbtnAgregar")

        self.layoutAccionesArchivos.addWidget(self.qbtnAgregar)

        self.qbtnQuitar = QPushButton(self.qfrmAccionesArchivos)
        self.qbtnQuitar.setObjectName(u"qbtnQuitar")
        self.qbtnQuitar.setEnabled(False)

        self.layoutAccionesArchivos.addWidget(self.qbtnQuitar)

        self.qbtnLimpiar = QPushButton(self.qfrmAccionesArchivos)
        self.qbtnLimpiar.setObjectName(u"qbtnLimpiar")
        self.qbtnLimpiar.setEnabled(False)

        self.layoutAccionesArchivos.addWidget(self.qbtnLimpiar)

        self.spacerAccionesArchivos = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.layoutAccionesArchivos.addItem(self.spacerAccionesArchivos)

        self.qlblContadorArchivos = QLabel(self.qfrmAccionesArchivos)
        self.qlblContadorArchivos.setObjectName(u"qlblContadorArchivos")

        self.layoutAccionesArchivos.addWidget(self.qlblContadorArchivos)


        self.layoutArchivos.addWidget(self.qfrmAccionesArchivos)

        self.qtblArchivos = QTableWidget(self.grpArchivos)
        if (self.qtblArchivos.columnCount() < 8):
            self.qtblArchivos.setColumnCount(8)
        __qtablewidgetitem = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(0, __qtablewidgetitem)
        __qtablewidgetitem1 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(1, __qtablewidgetitem1)
        __qtablewidgetitem2 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(2, __qtablewidgetitem2)
        __qtablewidgetitem3 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(3, __qtablewidgetitem3)
        __qtablewidgetitem4 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(4, __qtablewidgetitem4)
        __qtablewidgetitem5 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(5, __qtablewidgetitem5)
        __qtablewidgetitem6 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(6, __qtablewidgetitem6)
        __qtablewidgetitem7 = QTableWidgetItem()
        self.qtblArchivos.setHorizontalHeaderItem(7, __qtablewidgetitem7)
        self.qtblArchivos.setObjectName(u"qtblArchivos")
        self.qtblArchivos.setMinimumSize(QSize(0, 96))
        self.qtblArchivos.setAlternatingRowColors(True)
        self.qtblArchivos.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.qtblArchivos.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.qtblArchivos.setWordWrap(False)
        self.qtblArchivos.horizontalHeader().setStretchLastSection(True)
        self.qtblArchivos.verticalHeader().setVisible(False)

        self.layoutArchivos.addWidget(self.qtblArchivos)


        self.layoutPagina.addWidget(self.grpArchivos)

        self.qfrmFilaIntermedia = QFrame(self.qwdContenido)
        self.qfrmFilaIntermedia.setObjectName(u"qfrmFilaIntermedia")
        self.layoutFilaIntermedia = QHBoxLayout(self.qfrmFilaIntermedia)
        self.layoutFilaIntermedia.setSpacing(10)
        self.layoutFilaIntermedia.setObjectName(u"layoutFilaIntermedia")
        self.layoutFilaIntermedia.setContentsMargins(0, 0, 0, 0)
        self.grpEmpresa = QGroupBox(self.qfrmFilaIntermedia)
        self.grpEmpresa.setObjectName(u"grpEmpresa")
        self.layoutEmpresa = QVBoxLayout(self.grpEmpresa)
        self.layoutEmpresa.setSpacing(6)
        self.layoutEmpresa.setObjectName(u"layoutEmpresa")
        self.qledEmpresa = QLineEdit(self.grpEmpresa)
        self.qledEmpresa.setObjectName(u"qledEmpresa")
        self.qledEmpresa.setMaxLength(40)

        self.layoutEmpresa.addWidget(self.qledEmpresa)

        self.qlblAyudaEmpresa = QLabel(self.grpEmpresa)
        self.qlblAyudaEmpresa.setObjectName(u"qlblAyudaEmpresa")

        self.layoutEmpresa.addWidget(self.qlblAyudaEmpresa)


        self.layoutFilaIntermedia.addWidget(self.grpEmpresa)

        self.grpResumen = QGroupBox(self.qfrmFilaIntermedia)
        self.grpResumen.setObjectName(u"grpResumen")
        self.layoutResumen = QGridLayout(self.grpResumen)
        self.layoutResumen.setObjectName(u"layoutResumen")
        self.layoutResumen.setHorizontalSpacing(18)
        self.layoutResumen.setVerticalSpacing(2)
        self.qlblChecadasTitulo = QLabel(self.grpResumen)
        self.qlblChecadasTitulo.setObjectName(u"qlblChecadasTitulo")

        self.layoutResumen.addWidget(self.qlblChecadasTitulo, 0, 0, 1, 1)

        self.qlblEmpleadosTitulo = QLabel(self.grpResumen)
        self.qlblEmpleadosTitulo.setObjectName(u"qlblEmpleadosTitulo")

        self.layoutResumen.addWidget(self.qlblEmpleadosTitulo, 0, 1, 1, 1)

        self.qlblPeriodoTitulo = QLabel(self.grpResumen)
        self.qlblPeriodoTitulo.setObjectName(u"qlblPeriodoTitulo")

        self.layoutResumen.addWidget(self.qlblPeriodoTitulo, 0, 2, 1, 1)

        self.qlblChecadasValor = QLabel(self.grpResumen)
        self.qlblChecadasValor.setObjectName(u"qlblChecadasValor")

        self.layoutResumen.addWidget(self.qlblChecadasValor, 1, 0, 1, 1)

        self.qlblEmpleadosValor = QLabel(self.grpResumen)
        self.qlblEmpleadosValor.setObjectName(u"qlblEmpleadosValor")

        self.layoutResumen.addWidget(self.qlblEmpleadosValor, 1, 1, 1, 1)

        self.qlblPeriodoValor = QLabel(self.grpResumen)
        self.qlblPeriodoValor.setObjectName(u"qlblPeriodoValor")

        self.layoutResumen.addWidget(self.qlblPeriodoValor, 1, 2, 1, 1)


        self.layoutFilaIntermedia.addWidget(self.grpResumen)


        self.layoutPagina.addWidget(self.qfrmFilaIntermedia)

        self.qfrmFilaInferior = QFrame(self.qwdContenido)
        self.qfrmFilaInferior.setObjectName(u"qfrmFilaInferior")
        self.layoutFilaInferior = QHBoxLayout(self.qfrmFilaInferior)
        self.layoutFilaInferior.setSpacing(10)
        self.layoutFilaInferior.setObjectName(u"layoutFilaInferior")
        self.layoutFilaInferior.setContentsMargins(0, 0, 0, 0)
        self.grpProblemas = QGroupBox(self.qfrmFilaInferior)
        self.grpProblemas.setObjectName(u"grpProblemas")
        self.layoutProblemas = QVBoxLayout(self.grpProblemas)
        self.layoutProblemas.setSpacing(6)
        self.layoutProblemas.setObjectName(u"layoutProblemas")
        self.qlblSinProblemas = QLabel(self.grpProblemas)
        self.qlblSinProblemas.setObjectName(u"qlblSinProblemas")

        self.layoutProblemas.addWidget(self.qlblSinProblemas)

        self.qfrmBloqueos = QFrame(self.grpProblemas)
        self.qfrmBloqueos.setObjectName(u"qfrmBloqueos")
        self.layoutBloqueos = QVBoxLayout(self.qfrmBloqueos)
        self.layoutBloqueos.setSpacing(4)
        self.layoutBloqueos.setObjectName(u"layoutBloqueos")
        self.layoutBloqueos.setContentsMargins(0, 0, 0, 0)
        self.qlblBloqueosTitulo = QLabel(self.qfrmBloqueos)
        self.qlblBloqueosTitulo.setObjectName(u"qlblBloqueosTitulo")

        self.layoutBloqueos.addWidget(self.qlblBloqueosTitulo)

        self.qlstBloqueos = QListWidget(self.qfrmBloqueos)
        self.qlstBloqueos.setObjectName(u"qlstBloqueos")
        self.qlstBloqueos.setMinimumSize(QSize(0, 40))
        self.qlstBloqueos.setWordWrap(True)
        self.qlstBloqueos.setSelectionMode(QAbstractItemView.NoSelection)
        self.qlstBloqueos.setTextElideMode(Qt.ElideNone)
        self.qlstBloqueos.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.qlstBloqueos.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)

        self.layoutBloqueos.addWidget(self.qlstBloqueos)


        self.layoutProblemas.addWidget(self.qfrmBloqueos)

        self.qfrmAdvertencias = QFrame(self.grpProblemas)
        self.qfrmAdvertencias.setObjectName(u"qfrmAdvertencias")
        self.layoutAdvertencias = QVBoxLayout(self.qfrmAdvertencias)
        self.layoutAdvertencias.setSpacing(4)
        self.layoutAdvertencias.setObjectName(u"layoutAdvertencias")
        self.layoutAdvertencias.setContentsMargins(0, 0, 0, 0)
        self.qlblAdvertenciasTitulo = QLabel(self.qfrmAdvertencias)
        self.qlblAdvertenciasTitulo.setObjectName(u"qlblAdvertenciasTitulo")

        self.layoutAdvertencias.addWidget(self.qlblAdvertenciasTitulo)

        self.qlstAdvertencias = QListWidget(self.qfrmAdvertencias)
        self.qlstAdvertencias.setObjectName(u"qlstAdvertencias")
        self.qlstAdvertencias.setMinimumSize(QSize(0, 30))
        self.qlstAdvertencias.setWordWrap(True)
        self.qlstAdvertencias.setSelectionMode(QAbstractItemView.NoSelection)
        self.qlstAdvertencias.setTextElideMode(Qt.ElideNone)
        self.qlstAdvertencias.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.qlstAdvertencias.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)

        self.layoutAdvertencias.addWidget(self.qlstAdvertencias)


        self.layoutProblemas.addWidget(self.qfrmAdvertencias)


        self.layoutFilaInferior.addWidget(self.grpProblemas)

        self.grpRechazadas = QGroupBox(self.qfrmFilaInferior)
        self.grpRechazadas.setObjectName(u"grpRechazadas")
        self.layoutRechazadas = QVBoxLayout(self.grpRechazadas)
        self.layoutRechazadas.setSpacing(6)
        self.layoutRechazadas.setObjectName(u"layoutRechazadas")
        self.qtblRechazadas = QTableWidget(self.grpRechazadas)
        if (self.qtblRechazadas.columnCount() < 3):
            self.qtblRechazadas.setColumnCount(3)
        __qtablewidgetitem8 = QTableWidgetItem()
        self.qtblRechazadas.setHorizontalHeaderItem(0, __qtablewidgetitem8)
        __qtablewidgetitem9 = QTableWidgetItem()
        self.qtblRechazadas.setHorizontalHeaderItem(1, __qtablewidgetitem9)
        __qtablewidgetitem10 = QTableWidgetItem()
        self.qtblRechazadas.setHorizontalHeaderItem(2, __qtablewidgetitem10)
        self.qtblRechazadas.setObjectName(u"qtblRechazadas")
        self.qtblRechazadas.setMinimumSize(QSize(0, 56))
        self.qtblRechazadas.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.qtblRechazadas.setAlternatingRowColors(True)
        self.qtblRechazadas.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.qtblRechazadas.setWordWrap(False)
        self.qtblRechazadas.horizontalHeader().setStretchLastSection(True)
        self.qtblRechazadas.verticalHeader().setVisible(False)

        self.layoutRechazadas.addWidget(self.qtblRechazadas)

        self.chkAceptarRechazadas = QCheckBox(self.grpRechazadas)
        self.chkAceptarRechazadas.setObjectName(u"chkAceptarRechazadas")
        self.chkAceptarRechazadas.setEnabled(False)

        self.layoutRechazadas.addWidget(self.chkAceptarRechazadas)


        self.layoutFilaInferior.addWidget(self.grpRechazadas)


        self.layoutPagina.addWidget(self.qfrmFilaInferior)

        self.qfrmAccionFinal = QFrame(self.qwdContenido)
        self.qfrmAccionFinal.setObjectName(u"qfrmAccionFinal")
        self.layoutAccionFinal = QHBoxLayout(self.qfrmAccionFinal)
        self.layoutAccionFinal.setSpacing(10)
        self.layoutAccionFinal.setObjectName(u"layoutAccionFinal")
        self.layoutAccionFinal.setContentsMargins(0, 0, 0, 0)
        self.qlblEstadoGenerar = QLabel(self.qfrmAccionFinal)
        self.qlblEstadoGenerar.setObjectName(u"qlblEstadoGenerar")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.qlblEstadoGenerar.sizePolicy().hasHeightForWidth())
        self.qlblEstadoGenerar.setSizePolicy(sizePolicy)

        self.layoutAccionFinal.addWidget(self.qlblEstadoGenerar)

        self.qbtnGenerar = QPushButton(self.qfrmAccionFinal)
        self.qbtnGenerar.setObjectName(u"qbtnGenerar")
        self.qbtnGenerar.setEnabled(False)
        self.qbtnGenerar.setMinimumSize(QSize(190, 0))

        self.layoutAccionFinal.addWidget(self.qbtnGenerar)


        self.layoutPagina.addWidget(self.qfrmAccionFinal)

        self.layoutPagina.setStretch(1, 4)
        self.layoutPagina.setStretch(3, 3)
        self.qscrContenido.setWidget(self.qwdContenido)

        self.layoutRaiz.addWidget(self.qscrContenido)

        QWidget.setTabOrder(self.qbtnAgregar, self.qtblArchivos)
        QWidget.setTabOrder(self.qtblArchivos, self.qbtnQuitar)
        QWidget.setTabOrder(self.qbtnQuitar, self.qbtnLimpiar)
        QWidget.setTabOrder(self.qbtnLimpiar, self.qledEmpresa)
        QWidget.setTabOrder(self.qledEmpresa, self.chkAceptarRechazadas)
        QWidget.setTabOrder(self.chkAceptarRechazadas, self.qbtnGenerar)

        self.retranslateUi(frmConversionRelojes)

        QMetaObject.connectSlotsByName(frmConversionRelojes)
    # setupUi

    def retranslateUi(self, frmConversionRelojes):
        frmConversionRelojes.setWindowTitle(QCoreApplication.translate("frmConversionRelojes", u"Consolidar relojes", None))
        self.qlblTituloPagina.setText(QCoreApplication.translate("frmConversionRelojes", u"Consolidar relojes", None))
        self.qlblAyudaPagina.setText(QCoreApplication.translate("frmConversionRelojes", u"Elija los reportes de todos los relojes (Excel o CSV) y genere un solo archivo Gen\u00e9rico. Los originales no se modifican.", None))
        self.grpArchivos.setTitle(QCoreApplication.translate("frmConversionRelojes", u"1. Archivos de reloj", None))
        self.qbtnAgregar.setText(QCoreApplication.translate("frmConversionRelojes", u"Agregar archivos...", None))
#if QT_CONFIG(tooltip)
        self.qbtnAgregar.setToolTip(QCoreApplication.translate("frmConversionRelojes", u"Elegir uno o varios reportes de reloj (.xlsx, .xls o .csv)", None))
#endif // QT_CONFIG(tooltip)
        self.qbtnAgregar.setProperty(u"tipo", QCoreApplication.translate("frmConversionRelojes", u"primario", None))
        self.qbtnQuitar.setText(QCoreApplication.translate("frmConversionRelojes", u"Quitar", None))
#if QT_CONFIG(tooltip)
        self.qbtnQuitar.setToolTip(QCoreApplication.translate("frmConversionRelojes", u"Quitar de la lista los archivos seleccionados (no se borran del disco)", None))
#endif // QT_CONFIG(tooltip)
        self.qbtnLimpiar.setText(QCoreApplication.translate("frmConversionRelojes", u"Limpiar", None))
#if QT_CONFIG(tooltip)
        self.qbtnLimpiar.setToolTip(QCoreApplication.translate("frmConversionRelojes", u"Vaciar la lista (no se borra ning\u00fan archivo del disco)", None))
#endif // QT_CONFIG(tooltip)
        self.qlblContadorArchivos.setText(QCoreApplication.translate("frmConversionRelojes", u"Sin archivos", None))
        ___qtablewidgetitem = self.qtblArchivos.horizontalHeaderItem(0)
        ___qtablewidgetitem.setText(QCoreApplication.translate("frmConversionRelojes", u"Archivo", None))
        ___qtablewidgetitem1 = self.qtblArchivos.horizontalHeaderItem(1)
        ___qtablewidgetitem1.setText(QCoreApplication.translate("frmConversionRelojes", u"Reloj", None))
        ___qtablewidgetitem2 = self.qtblArchivos.horizontalHeaderItem(2)
        ___qtablewidgetitem2.setText(QCoreApplication.translate("frmConversionRelojes", u"Formato", None))
        ___qtablewidgetitem3 = self.qtblArchivos.horizontalHeaderItem(3)
        ___qtablewidgetitem3.setText(QCoreApplication.translate("frmConversionRelojes", u"Checadas", None))
        ___qtablewidgetitem4 = self.qtblArchivos.horizontalHeaderItem(4)
        ___qtablewidgetitem4.setText(QCoreApplication.translate("frmConversionRelojes", u"Empleados", None))
        ___qtablewidgetitem5 = self.qtblArchivos.horizontalHeaderItem(5)
        ___qtablewidgetitem5.setText(QCoreApplication.translate("frmConversionRelojes", u"Per\u00edodo", None))
        ___qtablewidgetitem6 = self.qtblArchivos.horizontalHeaderItem(6)
        ___qtablewidgetitem6.setText(QCoreApplication.translate("frmConversionRelojes", u"Rechazadas", None))
        ___qtablewidgetitem7 = self.qtblArchivos.horizontalHeaderItem(7)
        ___qtablewidgetitem7.setText(QCoreApplication.translate("frmConversionRelojes", u"Estado", None))
        self.grpEmpresa.setTitle(QCoreApplication.translate("frmConversionRelojes", u"2. Empresa", None))
        self.qledEmpresa.setPlaceholderText(QCoreApplication.translate("frmConversionRelojes", u"Por ejemplo: BATAB", None))
#if QT_CONFIG(tooltip)
        self.qledEmpresa.setToolTip(QCoreApplication.translate("frmConversionRelojes", u"Obligatoria. Se escribe en may\u00fasculas y va en la columna Department.", None))
#endif // QT_CONFIG(tooltip)
        self.qlblAyudaEmpresa.setText(QCoreApplication.translate("frmConversionRelojes", u"Obligatoria. Va en la columna Department.", None))
        self.grpResumen.setTitle(QCoreApplication.translate("frmConversionRelojes", u"3. Resumen", None))
        self.qlblChecadasTitulo.setText(QCoreApplication.translate("frmConversionRelojes", u"Checadas", None))
        self.qlblEmpleadosTitulo.setText(QCoreApplication.translate("frmConversionRelojes", u"Empleados", None))
        self.qlblPeriodoTitulo.setText(QCoreApplication.translate("frmConversionRelojes", u"Per\u00edodo", None))
        self.qlblChecadasValor.setText(QCoreApplication.translate("frmConversionRelojes", u"0", None))
        self.qlblEmpleadosValor.setText(QCoreApplication.translate("frmConversionRelojes", u"0", None))
        self.qlblPeriodoValor.setText(QCoreApplication.translate("frmConversionRelojes", u"\u2014", None))
        self.grpProblemas.setTitle(QCoreApplication.translate("frmConversionRelojes", u"4. Problemas", None))
        self.qlblSinProblemas.setText(QCoreApplication.translate("frmConversionRelojes", u"Sin problemas detectados.", None))
        self.qlblSinProblemas.setProperty(u"estado", QCoreApplication.translate("frmConversionRelojes", u"correcto", None))
        self.qlblBloqueosTitulo.setText(QCoreApplication.translate("frmConversionRelojes", u"Bloquean la generaci\u00f3n (0)", None))
        self.qlblBloqueosTitulo.setProperty(u"estado", QCoreApplication.translate("frmConversionRelojes", u"error", None))
        self.qlstBloqueos.setProperty(u"estado", QCoreApplication.translate("frmConversionRelojes", u"error", None))
        self.qlblAdvertenciasTitulo.setText(QCoreApplication.translate("frmConversionRelojes", u"Advertencias (0)", None))
        self.qlblAdvertenciasTitulo.setProperty(u"estado", QCoreApplication.translate("frmConversionRelojes", u"advertencia", None))
        self.qlstAdvertencias.setProperty(u"estado", QCoreApplication.translate("frmConversionRelojes", u"advertencia", None))
        self.grpRechazadas.setTitle(QCoreApplication.translate("frmConversionRelojes", u"Filas rechazadas", None))
        ___qtablewidgetitem8 = self.qtblRechazadas.horizontalHeaderItem(0)
        ___qtablewidgetitem8.setText(QCoreApplication.translate("frmConversionRelojes", u"Archivo", None))
        ___qtablewidgetitem9 = self.qtblRechazadas.horizontalHeaderItem(1)
        ___qtablewidgetitem9.setText(QCoreApplication.translate("frmConversionRelojes", u"Fila", None))
        ___qtablewidgetitem10 = self.qtblRechazadas.horizontalHeaderItem(2)
        ___qtablewidgetitem10.setText(QCoreApplication.translate("frmConversionRelojes", u"Motivo", None))
        self.chkAceptarRechazadas.setText(QCoreApplication.translate("frmConversionRelojes", u"Aceptar filas rechazadas", None))
#if QT_CONFIG(tooltip)
        self.chkAceptarRechazadas.setToolTip(QCoreApplication.translate("frmConversionRelojes", u"Continuar sin las filas rechazadas. Solo se habilita cuando hay filas rechazadas y se desmarca al cambiar la lista de archivos.", None))
#endif // QT_CONFIG(tooltip)
        self.qlblEstadoGenerar.setText(QCoreApplication.translate("frmConversionRelojes", u"Agregue los archivos de reloj para comenzar.", None))
        self.qbtnGenerar.setText(QCoreApplication.translate("frmConversionRelojes", u"Generar Gen\u00e9rico", None))
#if QT_CONFIG(tooltip)
        self.qbtnGenerar.setToolTip(QCoreApplication.translate("frmConversionRelojes", u"Guardar un solo archivo Gen\u00e9rico con las checadas de todos los relojes", None))
#endif // QT_CONFIG(tooltip)
        self.qbtnGenerar.setProperty(u"tipo", QCoreApplication.translate("frmConversionRelojes", u"primario", None))
    # retranslateUi

